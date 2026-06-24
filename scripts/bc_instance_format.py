#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
branch_and_cut 可读实例格式（与 convert_cap_orlib_to_bc.write_bc_instance 一致）。

- 首行 I J D K；次行 q；一行全局 b[0..D-1]；一行场景概率；J 行 f[j][d]；
  I 行整数需求 h[i][k]；J 行 s[j][k]；对每个 k 有 I 行运价 c[i][j][k]。
- 名义运价 c_ij 在文件中按 0.00001 缩放；q = M = 10 * max_{i,j}(0.00001 * c_ij)。
"""

from __future__ import annotations

from pathlib import Path
from typing import List, TextIO, Tuple

COST_SCALE = 1e-6


def fmt_round_int(x: float) -> str:
    """写出时四舍五入为整数。"""
    return str(int(round(x)))


def fmt_at_most_dp(x: float, dp: int = 4) -> str:
    """写出时最多保留 dp 位小数（四舍五入，去掉多余尾零）。"""
    s = f"{round(float(x), dp):.{dp}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def build_global_b(D: int, cap_orig: List[float]) -> List[float]:
    """b[0]<...<b[D-1]，b[D-1]=max_j cap_j，b[d]=0.7*b[d+1]。"""
    cap_max = max(cap_orig) if cap_orig else 1.0
    if cap_max <= 0.0:
        cap_max = 1.0
    b = [0.0] * D
    b[D - 1] = cap_max
    for d in range(D - 2, -1, -1):
        b[d] = 0.7 * b[d + 1]
    return b


def build_f_levels(D: int, fixed_orig: List[float]) -> List[List[float]]:
    """f[j][D-1]=原固定费，f[j][d]=0.9*f[j][d+1]。"""
    J = len(fixed_orig)
    f = [[0.0] * D for _ in range(J)]
    for j in range(J):
        f[j][D - 1] = max(0.0, fixed_orig[j])
        for d in range(D - 2, -1, -1):
            f[j][d] = 0.9 * f[j][d + 1]
    return f


def normalize_probs_bc(K: int, rng) -> List[float]:
    """Deprecated：保留兼容；新代码请用 sflcs_scaled_common.equal_probs。"""
    del rng
    if K <= 0:
        return []
    return [1.0 / K] * K


def write_bc_instance(
    out: TextIO,
    I: int,
    J: int,
    D: int,
    K: int,
    q: float,
    b: List[float],
    p: List[float],
    f: List[List[float]],
    h: List[List[float]],
    s: List[List[float]],
    c: List[List[List[float]]],
) -> None:
    out.write(f"{I} {J} {D} {K}\n")
    out.write(f"{fmt_at_most_dp(q)}\n")
    out.write(" ".join(fmt_round_int(bd) for bd in b) + "\n")
    out.write(" ".join(f"{pk:.16g}" for pk in p) + "\n")
    for j in range(J):
        out.write(" ".join(fmt_round_int(f[j][d]) for d in range(D)) + "\n")
    for i in range(I):
        out.write(" ".join(str(int(h[i][k])) for k in range(K)) + "\n")
    for j in range(J):
        out.write(" ".join(str(s[j][k]) for k in range(K)) + "\n")
    for k in range(K):
        for i in range(I):
            out.write(" ".join(fmt_at_most_dp(c[i][j][k]) for j in range(J)) + "\n")


def max_scaled_nominal(cost_nominal: List[List[float]]) -> float:
    m = 0.0
    for row in cost_nominal:
        for v in row:
            m = max(m, COST_SCALE * v)
    return m


def second_stage_to_bc(
    cost_nominal: List[List[float]],
    c_ref: List[List[List[float]]],
    q_ref: float,
) -> Tuple[float, List[List[List[float]]]]:
    """
    将「名义运价 + 掩码」参考二阶段（c_ref 为名义 c_ij 或 q_ref）转为求解器内数值尺度。
    """
    max_finite = max_scaled_nominal(cost_nominal)
    q_bc = 10.0 * max_finite if max_finite > 0.0 else 1.0
    I, J = len(cost_nominal), len(cost_nominal[0])
    K = len(c_ref[0][0])
    c_bc: List[List[List[float]]] = [[[0.0] * K for _ in range(J)] for _ in range(I)]
    tol = max(1e-6, 1e-9 * max(q_ref, 1.0))
    for k in range(K):
        for i in range(I):
            for j in range(J):
                cn = cost_nominal[i][j]
                if abs(c_ref[i][j][k] - q_ref) < tol:
                    c_bc[i][j][k] = q_bc
                else:
                    c_bc[i][j][k] = COST_SCALE * cn
    return q_bc, c_bc


def h_to_bc_int(h: List[List[float]]) -> List[List[float]]:
    """write_bc_instance 会 int() 一次；此处先 round 与 convert 的 round(gauss) 一致。"""
    return [[float(int(round(h[i][k]))) for k in range(len(h[0]))] for i in range(len(h))]


def global_b_scaled_lambda(D: int, cap_orig: List[float], lam: float) -> List[float]:
    return [lam * bd for bd in build_global_b(D, cap_orig)]


def scale_f_matrix(f: List[List[float]], alpha: float) -> List[List[float]]:
    return [[alpha * f[j][d] for d in range(len(f[0]))] for j in range(len(f))]


def write_scaled_instance_bc(
    out_path: Path,
    *,
    I: int,
    J: int,
    D: int,
    K: int,
    cap_orig: List[float],
    fixed_orig: List[float],
    cost_nominal: List[List[float]],
    ref: object,
    sweep: str,
    scale_val: float,
) -> None:
    """写出与 convert_cap_orlib_to_bc 布局一致的缩放实例（ref 为 ReferenceDraw）。"""
    if sweep == "lambda":
        b_g = global_b_scaled_lambda(D, cap_orig, scale_val)
        h_s = [
            [float(int(round(scale_val * ref.h[i][k]))) for k in range(K)]  # type: ignore[attr-defined]
            for i in range(I)
        ]
        f_m = build_f_levels(D, fixed_orig)
    elif sweep == "alpha":
        b_g = build_global_b(D, cap_orig)
        h_s = h_to_bc_int(ref.h)  # type: ignore[attr-defined]
        f_m = scale_f_matrix(build_f_levels(D, fixed_orig), scale_val)
    else:
        raise ValueError(f"unknown sweep {sweep!r}")

    q_bc, c_bc = second_stage_to_bc(cost_nominal, ref.c, ref.q)  # type: ignore[attr-defined]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as out:
        write_bc_instance(out, I, J, D, K, q_bc, b_g, ref.p, f_m, h_s, ref.s, c_bc)  # type: ignore[attr-defined]
