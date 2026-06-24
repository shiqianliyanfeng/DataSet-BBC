#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Shared logic for SFLCS-MC / SFLCS-PL scaled test instances (dataset.md §5.1–5.1.2).

- Per-facility capacity ladder b_{jd} and fixed charges f_{jd} (§5.1.1).
- One reference stochastic draw per (CAP core, |K|, |D|); λ- and α-sweeps overlay that draw.
"""

from __future__ import annotations

import hashlib
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Tuple

# "by_cap" | "by_scale" | "both"
LayoutMode = str


def iter_tokens(path: Path):
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            for tok in line.split():
                yield tok


def read_orlib_cap(path: Path) -> Tuple[int, int, List[float], List[float], List[float], List[List[float]]]:
    """
    OR-Library CAP: first line J I, J rows (fixed, cap), then per customer demand + J costs.

    Uses a full token buffer so truncated files raise ValueError instead of StopIteration.
    """
    tokens = list(iter_tokens(path))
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


def build_b_per_facility(D: int, cap_orig: List[float]) -> List[List[float]]:
    """b[j][d] with d=0 lowest tier; b[j][D-1] = facility capacity; b[j][d]=0.7*b[j][d+1]."""
    J = len(cap_orig)
    b = [[0.0] * D for _ in range(J)]
    for j in range(J):
        b[j][D - 1] = max(0.0, cap_orig[j])
        for d in range(D - 2, -1, -1):
            b[j][d] = 0.7 * b[j][d + 1]
    return b


def build_f_per_facility(D: int, fixed_orig: List[float]) -> List[List[float]]:
    """f[j][D-1] = fixed charge; f[j][d]=0.9*f[j][d+1] for lower tiers."""
    J = len(fixed_orig)
    f = [[0.0] * D for _ in range(J)]
    for j in range(J):
        f[j][D - 1] = max(0.0, fixed_orig[j])
        for d in range(D - 2, -1, -1):
            f[j][d] = 0.9 * f[j][d + 1]
    return f


def equal_probs(K: int) -> List[float]:
    """等概率场景权重 p_k = 1/K。"""
    if K <= 0:
        return []
    return [1.0 / K] * K


def normalize_probs(K: int, rng: random.Random) -> List[float]:
    vals = [rng.random() for _ in range(K)]
    s = sum(vals)
    if s <= 0.0:
        return [1.0 / K] * K
    return [v / s for v in vals]


def sample_trunc_normal(rng: random.Random, mu: float, sigma: float) -> float:
    return max(0.0, rng.gauss(mu, sigma))


def max_nominal_transport(cost: List[List[float]]) -> float:
    m = 0.0
    for row in cost:
        for v in row:
            m = max(m, v)
    return m


@dataclass
class ReferenceDraw:
    """Reference stochastic overlay (§5.1): same draw reused for all λ / α in a sweep."""

    I: int
    J: int
    D: int
    K: int
    cap_name: str
    seed: int
    p: List[float]
    h: List[List[float]]
    s: List[List[float]]
    c: List[List[List[float]]]
    q: float
    M: float
    cv_i: List[float] = field(repr=False)


def master_seed(base_seed: int, cap_stem: str, K: int, D: int) -> int:
    h = hashlib.md5(f"{cap_stem}|K={K}|D={D}".encode("utf-8")).hexdigest()[:8]
    return base_seed + int(h, 16) % 1_000_003


def draw_reference(
    I: int,
    J: int,
    D: int,
    K: int,
    demand_mu: List[float],
    cost_nominal: List[List[float]],
    cap_name: str,
    rng: random.Random,
    *,
    round_demands: bool = False,
) -> ReferenceDraw:
    """
    round_demands: True 时对每次抽样 int(round(·))；缩放 λ 场景下建议 False，再在写出 BC 时取整。
    """
    p = equal_probs(K)
    h = [[0.0] * K for _ in range(I)]
    cv_i: List[float] = []
    for i in range(I):
        mu = max(0.0, demand_mu[i])
        cv = rng.uniform(0.05, 0.35)
        cv_i.append(cv)
        sigma = mu * cv if mu > 0.0 else 0.0
        for k in range(K):
            v = sample_trunc_normal(rng, mu, sigma)
            h[i][k] = float(int(round(v))) if round_demands else v

    s = [[0.0] * K for _ in range(J)]
    for k in range(K):
        rate = rng.uniform(0.6, 1.0)
        for j in range(J):
            s[j][k] = 1.0 if rng.random() < rate else 0.0

    q = 10.0 * max_nominal_transport(cost_nominal)
    if q <= 0.0:
        q = 1.0
    M = q

    c = [[[0.0] * K for _ in range(J)] for _ in range(I)]
    for k in range(K):
        link_rate = rng.uniform(0.6, 1.0)
        for i in range(I):
            for j in range(J):
                if rng.random() < link_rate:
                    c[i][j][k] = cost_nominal[i][j]
                else:
                    c[i][j][k] = M

    return ReferenceDraw(
        I=I,
        J=J,
        D=D,
        K=K,
        cap_name=cap_name,
        seed=0,
        p=p,
        h=h,
        s=s,
        c=c,
        q=q,
        M=M,
        cv_i=cv_i,
    )


def scale_demands_and_capacities_lambda(
    h: List[List[float]],
    b: List[List[float]],
    lam: float,
) -> Tuple[List[List[float]], List[List[float]]]:
    h2 = [[lam * h[i][k] for k in range(len(h[0]))] for i in range(len(h))]
    b2 = [[lam * b[j][d] for d in range(len(b[0]))] for j in range(len(b))]
    return h2, b2


def scale_f_alpha(f: List[List[float]], alpha: float) -> List[List[float]]:
    return [[alpha * f[j][d] for d in range(len(f[0]))] for j in range(len(f))]


def scale_pl_segments_alpha(
    f_seg: List[List[float]],
    v_seg: List[List[float]],
    alpha: float,
) -> Tuple[List[List[float]], List[List[float]]]:
    """α 缩放：新截距 = α·f_j^l，新斜率 = α·v_j^l（参考段界 Z 不变）。"""
    f_out = [[alpha * f_seg[j][d] for d in range(len(f_seg[0]))] for j in range(len(f_seg))]
    v_out = [[alpha * v_seg[j][d] for d in range(len(v_seg[0]))] for j in range(len(v_seg))]
    return f_out, v_out


def z_bounds_from_ladder(b: List[List[float]]) -> Tuple[List[List[float]], List[List[float]]]:
    """§5.1.1：Z_j^{d,max}=b_{jd}，Z_j^{d,min}=b_{j,d-1}（d>=2），Z_j^{1,min}=0。"""
    J, D = len(b), len(b[0])
    Zmin = [[0.0 if d == 0 else b[j][d - 1] for d in range(D)] for j in range(J)]
    Zmax = [[b[j][d] for d in range(D)] for j in range(J)]
    return Zmin, Zmax


def pl_coeffs_from_ladder(
    b: List[List[float]],
    f: List[List[float]],
    u: List[float] | None = None,
) -> Tuple[List[List[float]], List[List[float]]]:
    """
    §5.1.1 仿射分段系数：返回 (f_seg, v_seg)，即截距 f_j^l 与斜率 v_j^l（u_j=1 时）。
    """
    J, D = len(b), len(b[0])
    if u is None:
        u = [1.0] * J
    f_seg = [[0.0] * D for _ in range(J)]
    v_seg = [[0.0] * D for _ in range(J)]
    for j in range(J):
        uj = u[j] if u[j] != 0.0 else 1.0
        for d in range(D):
            b_lo = 0.0 if d == 0 else b[j][d - 1]
            b_hi = b[j][d]
            f_lo = 0.0 if d == 0 else f[j][d - 1]
            f_hi = f[j][d]
            den = b_hi - b_lo
            if den <= 0.0:
                v_seg[j][d] = 0.0
                f_seg[j][d] = f_hi / uj
            else:
                v_seg[j][d] = (f_hi - f_lo) / (uj * den)
                f_seg[j][d] = f_hi / uj - v_seg[j][d] * b_hi
    return f_seg, v_seg


def scale_z_bounds_lambda(
    Zmin: List[List[float]],
    Zmax: List[List[float]],
    lam: float,
) -> Tuple[List[List[float]], List[List[float]]]:
    """λ 缩放：Z 边界相对参考 ×λ。"""
    Zmin2 = [[lam * Zmin[j][d] for d in range(len(Zmin[0]))] for j in range(len(Zmin))]
    Zmax2 = [[lam * Zmax[j][d] for d in range(len(Zmax[0]))] for j in range(len(Zmax))]
    return Zmin2, Zmax2


def parse_float_grid(s: str) -> List[float]:
    return [float(x.strip()) for x in s.split(",") if x.strip()]


def default_lambda_grid() -> List[float]:
    """与 dataset.md §5.1.2 文中 Λ 示例一致。"""
    return [1.0, 10.0, 100.0]


def default_alpha_grid() -> List[float]:
    """α 网格；正文未给默认示例时与 Λ 同阶便于对照。"""
    return [0.01, 0.1, 1.0]


def collect_cap_paths(input_dir: Path, pattern: str) -> List[Path]:
    paths = sorted(input_dir.glob(pattern))
    if not paths:
        raise FileNotFoundError(f"No files matching {pattern} in {input_dir}")
    return paths


def format_scale_for_dir(val: float) -> str:
    """
    用作子目录名：稳定、可读、避免多余小数位。
    """
    v = float(val)
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    s = format(v, ".12g").rstrip("0").rstrip(".")
    return s if s else "0"


def format_instance_dir(cap_stem: str, K: int, D: int) -> str:
    """实例根目录名，如 cap51_K100_D5。"""
    return f"{cap_stem}_K{K}_D{D}"


def instance_base_name(sweep: str, scale_val: float) -> str:
    """文件名主干：缩放类型与数值，如 instance_lambda_0.1。"""
    return f"instance_{sweep}_{format_scale_for_dir(scale_val)}"


@dataclass(frozen=True)
class OutputSlot:
    """一次写盘目标：目录 + 文件名主干（不含 _bc / _pl / .json 后缀）。"""

    directory: Path
    base_name: str


def resolve_output_slots(
    out_root: Path,
    layout: LayoutMode,
    cap_stem: str,
    sweep: str,
    scale_val: float,
    K: int,
    D: int,
) -> List[OutputSlot]:
    """
    by_cap（默认）：{out}/{cap51_K100_D5}/lambda/instance_lambda_0.1_bc.txt
    by_scale（扁平旧式）：{out}/lambda/cap51_K100_D5_lambda_0.1_bc.txt
    """
    inst_dir = format_instance_dir(cap_stem, K, D)
    base = instance_base_name(sweep, scale_val)
    slots: List[OutputSlot] = []
    if layout in ("by_scale", "both"):
        slots.append(OutputSlot(out_root / sweep, f"{inst_dir}_{sweep}_{format_scale_for_dir(scale_val)}"))
    if layout in ("by_cap", "both"):
        slots.append(OutputSlot(out_root / inst_dir / sweep, base))
    return slots


def sweeps_to_run(sweep: str) -> List[str]:
    """sweep 为 both 时依次生成 lambda 与 alpha 两套网格。"""
    if sweep == "both":
        return ["lambda", "alpha"]
    return [sweep]
