#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SFLCS-PL 实例格式，与 loadParamsFromFile 读入顺序一致：

  I J L K
  q
  p[0..K-1]
  u[0..J-1]
  v[j][l]   (J×L，分段斜率 v_j^l)
  f[j][l]   (J×L，分段截距 f_j^l)
  zMin[j][l], zMax[j][l]
  h[i][k], s[j][k]
  对每个 k：I 行 c[i][j][k]

投资 u_j(f[j][l] x_j^l + v[j][l] z_j^l)，默认 u_j≡1。
二阶段运价尺度与 branch_and_cut 一致（COST_SCALE、掩码 q）。
"""

from __future__ import annotations

from pathlib import Path
from typing import List, TextIO

from bc_instance_format import fmt_at_most_dp, fmt_round_int, second_stage_to_bc


def write_pl_params_file(
    out: TextIO,
    *,
    I: int,
    J: int,
    L: int,
    K: int,
    q: float,
    p: List[float],
    u: List[float],
    v_seg: List[List[float]],
    f_seg: List[List[float]],
    z_min: List[List[float]],
    z_max: List[List[float]],
    h: List[List[float]],
    s: List[List[float]],
    c: List[List[List[float]]],
) -> None:
    """写出 PL 参数文件（字段顺序与 C++ loadParamsFromFile 一致）。"""
    out.write(f"{I} {J} {L} {K}\n")
    out.write(f"{fmt_at_most_dp(q)}\n")
    out.write(" ".join(f"{pk:.16g}" for pk in p) + "\n")
    out.write(" ".join(f"{uj:.16g}" for uj in u) + "\n")
    for j in range(J):
        out.write(" ".join(fmt_at_most_dp(v_seg[j][l]) for l in range(L)) + "\n")
    for j in range(J):
        out.write(" ".join(fmt_round_int(f_seg[j][l]) for l in range(L)) + "\n")
    for j in range(J):
        out.write(" ".join(fmt_round_int(z_min[j][l]) for l in range(L)) + "\n")
    for j in range(J):
        out.write(" ".join(fmt_round_int(z_max[j][l]) for l in range(L)) + "\n")
    for i in range(I):
        out.write(" ".join(str(int(round(h[i][k]))) for k in range(K)) + "\n")
    for j in range(J):
        out.write(" ".join(str(int(s[j][k])) for k in range(K)) + "\n")
    for k in range(K):
        for i in range(I):
            out.write(" ".join(fmt_at_most_dp(c[i][j][k]) for j in range(J)) + "\n")


def write_scaled_pl_instance(
    out_path: Path,
    *,
    I: int,
    J: int,
    L: int,
    K: int,
    cost_nominal: List[List[float]],
    ref: object,
    u: List[float],
    v_seg: List[List[float]],
    f_seg: List[List[float]],
    z_min: List[List[float]],
    z_max: List[List[float]],
    h: List[List[float]],
    sweep: str,
    scale_val: float,
) -> None:
    """λ/α 缩放后的 PL 文件（二阶段与 BC 同尺度）。"""
    if sweep == "lambda":
        h_w = [
            [float(int(round(scale_val * ref.h[i][k]))) for k in range(K)]  # type: ignore[attr-defined]
            for i in range(I)
        ]
    else:
        h_w = [
            [float(int(round(ref.h[i][k]))) for k in range(K)]  # type: ignore[attr-defined]
            for i in range(I)
        ]

    q_bc, c_bc = second_stage_to_bc(cost_nominal, ref.c, ref.q)  # type: ignore[attr-defined]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as out:
        write_pl_params_file(
            out,
            I=I,
            J=J,
            L=L,
            K=K,
            q=q_bc,
            p=ref.p,  # type: ignore[attr-defined]
            u=u,
            v_seg=v_seg,
            f_seg=f_seg,
            z_min=z_min,
            z_max=z_max,
            h=h_w,
            s=ref.s,  # type: ignore[attr-defined]
            c=c_bc,
        )
