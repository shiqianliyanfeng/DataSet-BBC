#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generate scaled SFLCS-MC test instances (dataset.md §5.1.1–§5.1.2).

默认输出与 convert_cap_orlib_to_bc 相同的 branch_and_cut `.txt` 布局（全局 b、运价 1e-5 缩放、
场景权重 random()+0.1、整数需求）。可选额外写 JSON（论文用每设施阶梯等）。
"""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

from bc_instance_format import write_scaled_instance_bc

from sflcs_scaled_common import (
    build_b_per_facility,
    build_f_per_facility,
    collect_cap_paths,
    default_alpha_grid,
    default_lambda_grid,
    draw_reference,
    master_seed,
    parse_float_grid,
    read_orlib_cap,
    resolve_output_slots,
    scale_demands_and_capacities_lambda,
    scale_f_alpha,
    sweeps_to_run,
)


def instance_to_dict(
    *,
    variant: str,
    cap_stem: str,
    I: int,
    J: int,
    D: int,
    K: int,
    seed: int,
    sweep: str,
    scale: float,
    q: float,
    b: list[list[float]],
    f: list[list[float]],
    p: list[float],
    h: list[list[float]],
    s: list[list[float]],
    c: list[list[list[float]]],
) -> dict:
    return {
        "variant": variant,
        "cap_stem": cap_stem,
        "I": I,
        "J": J,
        "D": D,
        "K": K,
        "seed": seed,
        "sweep": sweep,
        "scale": scale,
        "q": q,
        "M": q,
        "b": b,
        "f": f,
        "p": p,
        "h": h,
        "s": s,
        "c": c,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate λ- or α-scaled SFLCS-MC instances.")
    ap.add_argument("--input_dir", type=Path, default=Path("cap_instances"))
    ap.add_argument("--out_dir", type=Path, default=Path("out_sflcs_mc_scaled"))
    ap.add_argument("--glob", default="cap*.txt")
    ap.add_argument(
        "--k",
        type=int,
        nargs="+",
        default=[1000],
        help="|K|，默认 500 1000 1500（dataset.md §5.1）",
    )
    ap.add_argument(
        "--d",
        type=int,
        nargs="+",
        default=[5],
        help="|D|，默认 5（dataset.md §5.1.1 报告实验）；可含 1 表示仅最高档",
    )
    ap.add_argument(
        "--sweep",
        choices=("lambda", "alpha", "both"),
        default="both",
        help="lambda / alpha / both（默认 both：同一 CAP 下生成两套缩放族）",
    )
    ap.add_argument("--lambda-grid", type=str, default="")
    ap.add_argument("--alpha-grid", type=str, default="")
    ap.add_argument("--base-seed", type=int, default=20260514)
    ap.add_argument(
        "--format",
        choices=("bc", "json", "both"),
        default="bc",
        help="bc: branch_and_cut .txt（默认）；json: 论文尺度 JSON；both: 两者",
    )
    ap.add_argument(
        "--layout",
        choices=("by_cap", "by_scale", "both"),
        default="by_cap",
        help="by_cap: {cap}_K{K}_D{D}/lambda|alpha/ 文件名含缩放值；by_scale: 顶层仅 lambda|alpha；both: 两种都写",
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
                # 需求在参考中保持浮点，λ 缩放后再 int(round(·)) 写入 BC，与 §5.1.2「先参考再缩放」一致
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

                for sweep_name in sweeps_to_run(args.sweep):
                    grid = grids_by_sweep[sweep_name]
                    for val in grid:
                        if sweep_name == "lambda":
                            h_s, b_s = scale_demands_and_capacities_lambda(ref.h, b_ref, val)
                            f_out = [row[:] for row in f_ref]
                            q_out = ref.q
                            h_out, b_out = h_s, b_s
                        else:
                            h_out = ref.h
                            b_out = [row[:] for row in b_ref]
                            f_out = scale_f_alpha(f_ref, val)
                            q_out = ref.q

                        slots = resolve_output_slots(
                            args.out_dir, args.layout, stem, sweep_name, val, K, D
                        )
                        for slot in slots:
                            slot.directory.mkdir(parents=True, exist_ok=True)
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

                            if args.format in ("json", "both"):
                                obj = instance_to_dict(
                                    variant="SFLCS-MC",
                                    cap_stem=stem,
                                    I=I,
                                    J=J,
                                    D=D,
                                    K=K,
                                    seed=seed,
                                    sweep=sweep_name,
                                    scale=val,
                                    q=q_out,
                                    b=b_out,
                                    f=f_out,
                                    p=ref.p,
                                    h=h_out,
                                    s=ref.s,
                                    c=ref.c,
                                )
                                json_path = slot.directory / f"{slot.base_name}.json"
                                with json_path.open("w", encoding="utf-8") as f:
                                    json.dump(obj, f, indent=2)
                                print(f"wrote {json_path}")


if __name__ == "__main__":
    main()
