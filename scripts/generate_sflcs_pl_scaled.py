#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate scaled SFLCS-PL test instances (dataset.md §5.1.1 CAP family, §5.1.2).

与配对 SFLCS-MC 共用同一参考二阶段。`_pl.txt` 为 loadParamsFromFile 可读格式；
可选 `_bc.txt`（branch_and_cut / MC 离散格式，--format bc 或 both）。
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from bc_instance_format import write_scaled_instance_bc
from pl_instance_format import write_scaled_pl_instance

from sflcs_scaled_common import (
    build_b_per_facility,
    build_f_per_facility,
    collect_cap_paths,
    default_alpha_grid,
    default_lambda_grid,
    draw_reference,
    master_seed,
    parse_float_grid,
    pl_coeffs_from_ladder,
    read_orlib_cap,
    resolve_output_slots,
    scale_demands_and_capacities_lambda,
    scale_f_alpha,
    scale_pl_segments_alpha,
    scale_z_bounds_lambda,
    sweeps_to_run,
    z_bounds_from_ladder,
)


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate λ- or α-scaled SFLCS-PL instances.")
    ap.add_argument("--input_dir", type=Path, default=Path("cap_instances"))
    ap.add_argument("--out_dir", type=Path, default=Path("out_sflcs_pl_scaled"))
    ap.add_argument("--glob", default="cap*.txt")
    ap.add_argument(
        "--k",
        type=int,
        nargs="+",
        default=[1000],
        help="|K|，默认 100 500 1000（dataset.md §5.1）",
    )
    ap.add_argument("--d", type=int, nargs="+", default=[5], help="默认 5；可含 1")
    ap.add_argument(
        "--sweep",
        choices=("lambda", "alpha", "both"),
        default="both",
        help="lambda / alpha / both（默认 both）",
    )
    ap.add_argument("--lambda-grid", type=str, default="")
    ap.add_argument("--alpha-grid", type=str, default="")
    ap.add_argument("--base-seed", type=int, default=20260514)
    ap.add_argument(
        "--format",
        choices=("pl", "bc", "both", "json"),
        default="pl",
        help="pl: loadParamsFromFile 格式 _pl.txt（默认）；bc: MC _bc.txt；both: 两者；json: 论文 JSON",
    )
    ap.add_argument(
        "--layout",
        choices=("by_cap", "by_scale", "both"),
        default="by_cap",
        help="by_cap: {cap}_K{K}_D{D}/lambda|alpha/；by_scale: 扁平 lambda|alpha/；both",
    )
    args = ap.parse_args()

    paths = collect_cap_paths(args.input_dir, args.glob)
    lambda_grid = parse_float_grid(args.lambda_grid) if args.lambda_grid.strip() else default_lambda_grid()
    alpha_grid = parse_float_grid(args.alpha_grid) if args.alpha_grid.strip() else default_alpha_grid()
    grids_by_sweep = {"lambda": lambda_grid, "alpha": alpha_grid}

    args.out_dir.mkdir(parents=True, exist_ok=True)

    for path in paths:
        try:
            I, J, fixed, cap, demand, cost = read_orlib_cap(path)
        except ValueError as e:
            print(f"SKIP {path.name}: {e}")
            continue
        stem = path.stem
        for K in args.k:
            for D in args.d:
                if D < 1:
                    raise SystemExit("D must be >= 1")
                seed = master_seed(args.base_seed, stem, K, D)
                rng = random.Random(seed)
                b_ref = build_b_per_facility(D, cap)
                f_ref = build_f_per_facility(D, fixed)
                ref = draw_reference(
                    I,
                    J,
                    D,
                    K,
                    demand,
                    cost,
                    stem,
                    rng,
                    round_demands=False,
                )
                ref.seed = seed

                Zmin_ref, Zmax_ref = z_bounds_from_ladder(b_ref)
                f_seg_ref, v_seg_ref = pl_coeffs_from_ladder(b_ref, f_ref)

                for sweep_name in sweeps_to_run(args.sweep):
                    grid = grids_by_sweep[sweep_name]
                    for val in grid:
                        if sweep_name == "lambda":
                            h_out, b_scaled = scale_demands_and_capacities_lambda(ref.h, b_ref, val)
                            Zmin, Zmax = scale_z_bounds_lambda(Zmin_ref, Zmax_ref, val)
                            f_seg, v_seg = pl_coeffs_from_ladder(b_scaled, f_ref)
                            f_disc = [row[:] for row in f_ref]
                            b_out = b_scaled
                        else:
                            h_out = ref.h
                            b_out = [row[:] for row in b_ref]
                            f_disc = scale_f_alpha(f_ref, val)
                            Zmin = [row[:] for row in Zmin_ref]
                            Zmax = [row[:] for row in Zmax_ref]
                            f_seg, v_seg = scale_pl_segments_alpha(f_seg_ref, v_seg_ref, val)

                        slots = resolve_output_slots(
                            args.out_dir, args.layout, stem, sweep_name, val, K, D
                        )
                        u = [1.0] * J
                        for slot in slots:
                            slot.directory.mkdir(parents=True, exist_ok=True)
                            if args.format in ("pl", "both"):
                                pl_path = slot.directory / f"{slot.base_name}_pl.txt"
                                write_scaled_pl_instance(
                                    pl_path,
                                    I=I,
                                    J=J,
                                    L=D,
                                    K=K,
                                    cost_nominal=cost,
                                    ref=ref,
                                    u=u,
                                    v_seg=v_seg,
                                    f_seg=f_seg,
                                    z_min=Zmin,
                                    z_max=Zmax,
                                    h=h_out,
                                    sweep=sweep_name,
                                    scale_val=val,
                                )
                                print(f"wrote {pl_path}")

                            if args.format in ("bc", "both"):
                                bc_path = slot.directory / f"{slot.base_name}_bc.txt"
                                write_scaled_instance_bc(
                                    bc_path,
                                    I=I,
                                    J=J,
                                    D=D,
                                    K=K,
                                    cap_orig=cap,
                                    fixed_orig=fixed,
                                    cost_nominal=cost,
                                    ref=ref,
                                    sweep=sweep_name,
                                    scale_val=val,
                                )
                                print(f"wrote {bc_path}")

                            if args.format == "json":
                                obj = {
                                    "variant": "SFLCS-PL",
                                    "cap_stem": stem,
                                    "I": I,
                                    "J": J,
                                    "D": D,
                                    "K": K,
                                    "seed": seed,
                                    "sweep": sweep_name,
                                    "scale": val,
                                    "u": [1.0] * J,
                                    "q": ref.q,
                                    "M": ref.q,
                                    "b_discrete": b_out,
                                    "f_discrete": f_disc,
                                    "Zmin": Zmin,
                                    "Zmax": Zmax,
                                    "f_seg": f_seg,
                                    "v_seg": v_seg,
                                    "p": ref.p,
                                    "h": h_out,
                                    "s": ref.s,
                                    "c": ref.c,
                                }
                                json_path = slot.directory / f"{slot.base_name}.json"
                                with json_path.open("w", encoding="utf-8") as f:
                                    json.dump(obj, f, indent=2)
                                print(f"wrote {json_path}")


if __name__ == "__main__":
    main()
