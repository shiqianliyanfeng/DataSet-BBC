#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
将 OR-Library CAP 格式（cap*.txt）改造为 branch_and_cut.cpp 可读格式。

规则见 docs/dataset.md：
- D=5：容量档 b 由全局 max 原容量按 0.7 倍自最高档向低档递推（与文档「低档=0.7×高档」一致；
  因求解器 b[d] 为全局量，最高档取 max_j cap_j）。
- 固定费：原固定费为最高档 f[j][D-1]，低档 f[j][d]=0.9*f[j][d+1]。
- 可选：在得到整梯 f[j][d] 后做可乘性扰动 f[j][d]←f[j][d]*U[1−ε,1+ε]（`--f_noise_rel ε`），再按档单调修正，避免低档高于高档。
- K、场景概率、需求正态波动、供给侧 s、链路可达性 → 运输成本大 M（M=q）与 q=10*max 基础运价。

用法:
  python scripts/convert_cap_orlib_to_bc.py --input_dir cap_instances --out_dir cap_benchmark --k 100
  python scripts/convert_cap_orlib_to_bc.py ... --f_noise_rel 0.05
"""

from __future__ import annotations

import argparse
import hashlib
import random
from pathlib import Path
from typing import List, Tuple

from bc_instance_format import COST_SCALE, build_global_b, build_f_levels, write_bc_instance
from sflcs_scaled_common import equal_probs


def read_orlib_cap(path: Path) -> Tuple[int, int, List[float], List[float], List[float], List[List[float]]]:
    """
    OR-Library cap: 首行 J I（设施数、客户数），J 行 (fixed, cap)，
    对每个客户：需求 + J 个运价（可跨行）。
    返回 (I, J, fixed, cap, demand, cost) 其中 cost[i][j] 为客户 i→设施 j。

    先读入全部 token；若文件截断则抛出 ValueError（避免 StopIteration）。
    """
    tokens: List[str] = []
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            tokens.extend(line.split())
    n = len(tokens)
    if n < 2:
        raise ValueError(f"{path}: need at least J and I, found {n} token(s)")

    idx = 0
    J = int(tokens[idx])
    I = int(tokens[idx + 1])
    idx += 2
    need = 2 * J + I * (1 + J)
    if idx + need > n:
        raise ValueError(
            f"{path}: file appears truncated or not in OR-Library CAP layout. "
            f"Declared J={J}, I={I} require {need} values after header, "
            f"but only {n - idx} token(s) remain (total {n} tokens; expected {idx + need})."
        )

    fixed: List[float] = []
    cap: List[float] = []
    for _ in range(J):
        fixed.append(float(tokens[idx]))
        cap.append(float(tokens[idx + 1]))
        idx += 2

    demand: List[float] = []
    cost: List[List[float]] = []
    for _i in range(I):
        demand.append(float(tokens[idx]))
        idx += 1
        row = [float(tokens[idx + j]) for j in range(J)]
        idx += J
        cost.append(row)

    if idx != n:
        raise ValueError(f"{path}: expected no trailing tokens after CAP data, but {n - idx} extra token(s) remain.")
    return I, J, fixed, cap, demand, cost


def perturb_f_levels(f: List[List[float]], rng: random.Random, rel: float) -> None:
    """
    对 f[j][d] 做可乘性均匀扰动，并保证随 d 非降（低档费 ≤ 高档费，与 0.9 梯一致）。
    rel∈[0,1) 为相对幅度；rel=0 时不修改。
    """
    if rel <= 0.0:
        return
    rel = min(max(rel, 0.0), 0.99)
    lo, hi = 1.0 - rel, 1.0 + rel
    J, D = len(f), len(f[0])
    for j in range(J):
        for d in range(D):
            f[j][d] = max(0.0, f[j][d] * rng.uniform(lo, hi))
        for d in range(1, D):
            if f[j][d] < f[j][d - 1]:
                f[j][d] = f[j][d - 1]


def sample_trunc_normal(rng: random.Random, mu: float, sigma: float) -> float:
    v = rng.gauss(mu, sigma)
    return max(0.0, v)


def build_stochastic_instance(
    I: int,
    J: int,
    D: int,
    K: int,
    fixed_orig: List[float],
    cap_orig: List[float],
    demand_base: List[float],
    cost_base: List[List[float]],
    rng: random.Random,
    f_noise_rel: float,
) -> Tuple[float, List[float], List[float], List[List[float]], List[List[float]], List[List[List[float]]]]:
    b = build_global_b(D, cap_orig)
    f = build_f_levels(D, fixed_orig)
    perturb_f_levels(f, rng, f_noise_rel)
    p = equal_probs(K)

    h: List[List[float]] = [[0.0] * K for _ in range(I)]
    for i in range(I):
        mu = max(0.0, demand_base[i])
        cv = rng.uniform(0.05, 0.35)
        sigma = mu * cv if mu > 0 else 0.0
        for k in range(K):
            h[i][k] = round(sample_trunc_normal(rng, mu, sigma))

    s: List[List[float]] = [[0.0] * K for _ in range(J)]
    for k in range(K):
        rate = rng.uniform(0.6, 1.0)
        for j in range(J):
            s[j][k] = 1.0 if rng.random() < rate else 0.0

    max_finite = 0.0
    for i in range(I):
        for j in range(J):
            max_finite = max(max_finite, COST_SCALE * cost_base[i][j])

    q = 10.0 * max_finite if max_finite > 0 else 1.0

    c: List[List[List[float]]] = [[[0.0] * K for _ in range(J)] for _ in range(I)]
    for k in range(K):
        link_rate = rng.uniform(0.6, 1.0)
        for i in range(I):
            for j in range(J):
                if rng.random() < link_rate:
                    c[i][j][k] = COST_SCALE * cost_base[i][j]
                else:
                    c[i][j][k] = q

    return q, b, p, f, h, s, c


def main() -> None:
    ap = argparse.ArgumentParser(description="Convert OR-Library CAP to branch_and_cut instance format.")
    ap.add_argument("--input_dir", type=Path, default=Path("cap_instance"), help="Directory with cap*.txt")
    ap.add_argument("--out_dir", type=Path, default=Path("cap_benchmark"), help="Output directory")
    ap.add_argument("--glob", default="cap*.txt", help="Input filename glob")
    ap.add_argument("--k", type=int, default=500, choices=(100, 200, 500), help="Number of scenarios K")
    ap.add_argument("--d", type=int, default=5, help="Capacity levels D (default 5 per dataset.md)")
    ap.add_argument("--seed", type=int, default=20260407, help="RNG seed per file (offset by hash of name)")
    ap.add_argument(
        "--f_noise_rel",
        type=float,
        default=0.5,
        help="Relative multiplicative noise on each f[j][d]: multiply by U[1-ε,1+ε], ε in [0,0.99] (default 0: unchanged)",
    )
    args = ap.parse_args()

    D = args.d
    if D < 2:
        raise SystemExit("D must be >= 2")

    paths = sorted(args.input_dir.glob(args.glob))
    if not paths:
        raise SystemExit(f"No files matching {args.glob} in {args.input_dir}")

    args.out_dir.mkdir(parents=True, exist_ok=True)

    for path in paths:
        try:
            I, J, fixed, cap, demand, cost = read_orlib_cap(path)
        except ValueError as e:
            print(f"SKIP {path.name}: {e}")
            continue
        h32 = int(hashlib.md5(path.name.encode("utf-8")).hexdigest()[:8], 16)
        seed = args.seed + (h32 % 1_000_003)
        rng = random.Random(seed)
        q, b, p, f, h, s, c = build_stochastic_instance(
            I, J, D, args.k, fixed, cap, demand, cost, rng, args.f_noise_rel
        )
        out_path = args.out_dir / (path.stem + "_bc.txt")
        with out_path.open("w", encoding="utf-8") as out:
            write_bc_instance(out, I, J, D, args.k, q, b, p, f, h, s, c)
        print(f"wrote {out_path}  I={I} J={J} D={D} K={args.k}  seed={seed}  f_noise_rel={args.f_noise_rel}")


if __name__ == "__main__":
    main()
