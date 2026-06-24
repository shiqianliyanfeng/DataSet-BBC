# data_set：SFLCS 测试数据生成

本仓库根据 `dataset.md`（§5.1–§5.1.2）从 **OR-Library CAP** 确定性实例生成两阶段随机 **SFLCS-MC**（多档离散容量）与 **SFLCS-PL**（分段线性容量投资）测试数据，并支持 **需求–容量缩放 λ** 与 **一阶段费用缩放 α** 网格。

---

## 目录结构

```
data_set/
├── cap_instances/          # OR-Library 源文件 capXX.txt（默认输入）
├── cap_instances_/         # 备用 CAP 源目录（可与 cap_instances 二选一）
├── data/                   # 试跑输出示例（如 data/test_mc、data/test_pl）
├── dataset.md              # 论文数据生成规范
├── readme.md               # 本说明
├── sflcs_scaled_common.py  # CAP 解析、参考抽样、阶梯/分段、输出路径
├── bc_instance_format.py   # branch_and_cut / MC 文本格式与写出精度
├── pl_instance_format.py   # PL 求解器 loadParamsFromFile 格式
├── convert_cap_orlib_to_bc.py   # CAP → 单次随机 _bc.txt（不做 λ/α 网格）
├── generate_sflcs_mc_scaled.py  # SFLCS-MC 缩放族
└── generate_sflcs_pl_scaled.py  # SFLCS-PL 缩放族
```

**环境**：Python 3.7+，无第三方依赖。请在仓库根目录 `data_set/` 下运行命令。

---

## 快速开始

### 1. 准备输入（OR-Library CAP）

- 目录中放 **原始** `cap41.txt`、`cap51.txt` 等（来自 [OR-Library CAP](http://people.brunel.ac.uk/~mastjjb/jeb/orlib/capinfo.html)）。
- **不要**把已生成的 `*_bc.txt` / `*_pl.txt` 与源文件混在同一目录并用 `--glob cap*.txt`，否则会被误当作 CAP 解析并 `SKIP`。
- 推荐：`--input_dir cap_instances` 或 `cap_instances_`，glob 用 `--glob 'cap[0-9]*.txt'` 或 `--glob cap41.txt`。

**CAP 文件布局**（`read_orlib_cap` 按空白分隔 token 顺序读）：

```
J  I                          ← 设施数、客户数（注意：首行是 J I，返回值顺序是 I,J）
f_1  cap_1                    ← J 行：每设施 (固定费, 容量)
...
d_1  c_1,1 … c_1,J           ← 每客户：需求 + 到各设施运价
...
```

### 2. 生成 SFLCS-MC（branch_and_cut）

```bash
python3 generate_sflcs_mc_scaled.py \
  --input_dir cap_instances \
  --out_dir out_mc_scaled
```

默认：每个 CAP × 每个 `K,D` × **λ 与 α 各 3 个点** × 输出 `_bc.txt`。

### 3. 生成 SFLCS-PL（loadParamsFromFile）

```bash
python3 generate_sflcs_pl_scaled.py \
  --input_dir cap_instances \
  --out_dir out_pl_scaled
```

默认：同上，主输出为 **`_pl.txt`**；需要与 MC 对照时加 `--format both`（额外写 `_bc.txt`）。

### 4. 试跑（小规模）

在仓库根目录执行：

```bash
python3 generate_sflcs_mc_scaled.py \
  --input_dir cap_instances \
  --glob cap41.txt --k 100 --d 5 \
  --sweep lambda --lambda-grid 1 \
  --out_dir data/test_mc
```

```bash
python3 generate_sflcs_pl_scaled.py \
  --input_dir cap_instances \
  --glob cap41.txt --k 100 --d 5 \
  --sweep lambda --lambda-grid 1 \
  --out_dir data/test_pl
```

试跑输出示例：`data/test_mc/cap41_K100_D5/lambda/instance_lambda_1_bc.txt`、`data/test_pl/cap41_K100_D5/lambda/instance_lambda_1_pl.txt`。

---

## 输出目录（默认 `--layout by_cap`）

每个 **CAP + 场景数 K + 容量档 D** 一个文件夹，其下 **`lambda`**、**`alpha`** 两个子目录；缩放数值在文件名中。

```
out_mc_scaled/
  cap41_K500_D5/
    lambda/
      instance_lambda_1_bc.txt
      instance_lambda_10_bc.txt
      ...
    alpha/
      instance_alpha_0.01_bc.txt
      ...
```

PL 脚本在同结构下生成 `instance_*_pl.txt`（及可选 `instance_*_bc.txt`）。

### 旧式扁平目录（`--layout by_scale`）

```
out_dir/lambda/cap41_K500_D5_lambda_0.1_bc.txt
out_dir/alpha/cap41_K500_D5_alpha_0.1_bc.txt
```

`--layout both` 可同时写出上述两种路径（内容相同）。

---

## 命令行参数

以下参数在 **`generate_sflcs_mc_scaled.py`** 与 **`generate_sflcs_pl_scaled.py`** 中通用（默认值以各脚本 `argparse` 为准）。

| 参数 | 默认 | 说明 |
|------|------|------|
| `--input_dir` | `cap_instances` | OR-Library CAP 目录 |
| `--out_dir` | `out_sflcs_mc_scaled` / `out_sflcs_pl_scaled` | 输出根目录 |
| `--glob` | `cap*.txt` | 输入文件匹配；注意排除 `*_bc.txt` |
| `--k` | `1000` | 场景数 \|K\|，可多个，如 `--k 100 500 1000` |
| `--d` | `5` | 容量档数 \|D\|（论文报告实验为 5）；可传 `1 5` |
| `--sweep` | `both` | `lambda` / `alpha` / `both` |
| `--lambda-grid` | （见下） | 逗号分隔 λ，如 `1,10,100` |
| `--alpha-grid` | （见下） | 逗号分隔 α |
| `--base-seed` | `20260514` | 基础种子；每个 `(CAP,K,D)` 再哈希偏移 |
| `--layout` | `by_cap` | `by_cap` / `by_scale` / `both` |
| `--format` | MC:`bc`；PL:`pl` | 见下表 |

### `--format` 输出类型

| 脚本 | `bc` | `pl` | `both` | `json` |
|------|------|------|--------|--------|
| MC | `_bc.txt` | — | — | 论文尺度 JSON |
| PL | `_bc.txt` | `_pl.txt`（默认） | 两者 | 论文尺度 JSON |

### 默认 λ / α 网格（代码）

未传 `--lambda-grid` / `--alpha-grid` 时使用 `sflcs_scaled_common.py`：

```python
def default_lambda_grid() -> List[float]:
    return [1.0, 10.0, 100.0]

def default_alpha_grid() -> List[float]:
    return [0.01, 0.1, 1.0]
```

命令行覆盖示例：

```bash
python3 generate_sflcs_pl_scaled.py \
  --sweep alpha --alpha-grid "0.1,1,10" \
  --lambda-grid "1,10,100"
```

### `--sweep` 与缩放含义（§5.1.2）

| 模式 | 改动 | 不变 |
|------|------|------|
| **λ** | \(h_i^k \leftarrow \lambda h_i^k\)；MC 全局 `b` / PL 的 \(Z\) 边界 ×λ；PL 的 \((f_j^l,v_j^l)\) 由缩放阶梯 \((\lambda b_{jd}, f_{jd})\) 经 `pl_coeffs_from_ladder` **重算**（仿射段严格过离散锚点） | 离散 \(f_{jd}\)、二阶段 \(c_{ij}^k,q,s_j^k\) |
| **α** | \(f_{jd} \leftarrow \alpha f_{jd}\)；PL 段界不变，\(f_j^l,v_j^l\) 相对参考 ×α | 需求、容量断点、二阶段数据 |

同一 `(CAP, K, D)` 只抽样一次参考随机场景，网格上**复用**该参考（不重新抽样）。

---

## 实例文件格式

求解器文件（`_bc.txt` / `_pl.txt`）在写出时做**精度规整**（内部仍用浮点计算）：

| 规整规则 | 适用字段 |
|----------|----------|
| `int(round(·))` | MC：`b[0..D-1]`、`f[j][d]`；PL：`f[j][l]`、`zMin[j][l]`、`zMax[j][l]` |
| 最多 **4 位小数** | `q`、`c[i][j][k]`（MC/PL）；PL 的 `v[j][l]` |
| 整数 | `h[i][k]`（四舍五入）；PL 的 `s[j][k]` 为 `0`/`1` |

实现：`bc_instance_format.fmt_round_int`、`fmt_at_most_dp`（默认 4 位小数）。

### A. MC / branch_and_cut（`_bc.txt`）

由 `bc_instance_format.write_bc_instance` 定义，与 `convert_cap_orlib_to_bc.py` 一致：

| 顺序 | 内容 | 写出类型 |
|------|------|----------|
| 1 | `I J D K` | 整数 |
| 2 | `q` | 最多 4 位小数 |
| 3 | 全局 `b[0..D-1]`（`b[D-1]=max_j cap_j`，`b[d]=0.7*b[d+1]`；λ 时 ×λ） | **整数** |
| 4 | `p[k]`（等概率 \(1/K\)） | 小数 |
| 5 | `J` 行 `f[j][d]`（`f[j][D-1]`=原固定费，`f[j][d]=0.9*f[j][d+1]`） | **整数** |
| 6 | `I` 行需求 `h[i][k]` | **整数** |
| 7 | `J` 行 `s[j][k]` | 0/1（MC 文件中常为 `0.0`/`1.0`） |
| 8 | 每个 `k`：`I` 行 `c[i][j][k]` | 最多 **4 位小数** |

运价：可用链路为 **`COST_SCALE * c_ij`**（`COST_SCALE = 1e-6`）；不可用链路为 `q`；`q = 10 * max_{i,j}(COST_SCALE * c_ij)`。

> **说明**：论文 JSON 中为**每设施** \(b_{jd}, f_{jd}\)；`_bc.txt` 使用**全局一条** `b`（求解器约定），与 JSON 含义不同。

### B. PL / loadParamsFromFile（`_pl.txt`）

由 `pl_instance_format.write_pl_params_file` 定义（`L = D`）。C++ 侧字段名 `a`/`b` 对应截距/斜率，本仓库生成器记为 `f_seg`/`v_seg`：

| 顺序 | 内容 | 写出类型 | 含义 |
|------|------|----------|------|
| 1 | `I J L K` | 整数 | |
| 2 | `q` | 最多 4 位小数 | 与 BC 同尺度 |
| 3 | `p[k]` | 小数 | 等概率 \(p_k=1/K\) |
| 4 | `u[j]` | 小数 | 默认全 `1` |
| 5 | `v[j][l]`（J 行） | 最多 **4 位小数** | 分段斜率 \(v_j^l\) |
| 6 | `f[j][l]`（J 行） | **整数** | 分段截距 \(f_j^l\) |
| 7 | `zMin[j][l]`（J 行） | **整数** | |
| 8 | `zMax[j][l]`（J 行） | **整数** | |
| 9 | `h[i][k]`（I 行） | **整数** | |
| 10 | `s[j][k]`（J 行） | **0/1 整数** | |
| 11 | 每个 `k`：`I` 行 `c[i][j][k]` | 最多 **4 位小数** | |

投资形式：\(u_j(f_j^l x_j^l + v_j^l z_j^l)\)。分段系数由 `pl_coeffs_from_ladder(b, f)` 从离散阶梯锚点构造；λ 缩放时对 \((\lambda b, f)\) 重算，使仿射段过 \((\lambda b_{j,d-1}, f_{j,d-1})\) 与 \((\lambda b_{jd}, f_{jd})\)。

### C. JSON（`--format json`）

名义运价、每设施离散阶梯 `b[j][d]`、`f[j][d]`、PL 的 `f_seg`/`v_seg`/`Zmin`/`Zmax` 等，便于与 `dataset.md` 对照；**保留完整浮点**，不经上述取整；**不**直接给求解器读入。

---

## 单次转换（无 λ/α 网格）

若只需从 CAP 生成**一份**随机 MC 实例：

```bash
python3 convert_cap_orlib_to_bc.py \
  --input_dir cap_instances \
  --out_dir cap_benchmark \
  --k 500 --d 5 \
  --f_noise_rel 0
```

输出：`cap_benchmark/cap41_bc.txt`。可选 `--f_noise_rel` 对固定费阶梯做乘性扰动。写出精度与缩放脚本相同。

---

## 与 `dataset.md` 的关系

| 项目 | 实现 |
|------|------|
| 二阶段抽样 | 等概率 \(p_k=1/K\)；\(h_i^k\) 截断正态、链路掩码、名义 \(q=10\max c_{ij}\) |
| MC 阶梯 | JSON：**每设施** \(b_{jd}, f_{jd}\)；`_bc.txt`：**全局** `b` |
| PL 分段 | `z_bounds_from_ladder` + `pl_coeffs_from_ladder`；λ 时对缩放阶梯重算系数 |
| 可重复性 | `master_seed(base, cap_stem, K, D)` 固定参考；λ/α 仅确定性缩放 |

详细公式见 `dataset.md`。

---

## 常见问题

### `SKIP capXX_bc.txt: ... trailing tokens ...`

输入目录混入了 **`capXX_bc.txt`**。请只保留 **`capXX.txt`** 源文件，或改用更窄的 `--glob`。

### `SKIP cap124.txt: file appears truncated ...`

OR-Library 文件不完整。请重新下载完整 `cap124.txt`。

### 生成文件很多 / 耗时长

规模约为 `#CAP × #K × #D × (#λ + #α) × (#layout)`。试跑时缩小：

```bash
--input_dir cap_instances --glob cap41.txt \
  --k 100 --d 5 --sweep lambda --lambda-grid 1
```

### MC 与 PL 的 `_bc.txt` 是否一致？

在同一 `(CAP,K,D,λ或α)` 下，PL 脚本 `--format both` 写出的 `_bc.txt` 与 MC 脚本**二阶段一致**（同一参考种子）；PL 另写 `_pl.txt` 描述一阶段分段。

---

## 模块说明

| 文件 | 作用 |
|------|------|
| `sflcs_scaled_common.py` | `read_orlib_cap`、`draw_reference`、`equal_probs`、`z_bounds_from_ladder`、`pl_coeffs_from_ladder`、`resolve_output_slots`、默认网格 |
| `bc_instance_format.py` | `write_bc_instance`、`second_stage_to_bc`、`fmt_round_int` / `fmt_at_most_dp`、`write_scaled_instance_bc` |
| `pl_instance_format.py` | `write_pl_params_file`、`write_scaled_pl_instance` |
| `generate_sflcs_mc_scaled.py` | MC 缩放族主程序 |
| `generate_sflcs_pl_scaled.py` | PL 缩放族主程序 |
| `convert_cap_orlib_to_bc.py` | 单次 CAP→BC，含可选 `f` 扰动 |

---

## 示例：只生成 α 族、自定义网格

```bash
python3 scripts/generate_sflcs_mc_scaled.py \
  --input_dir cap_instances_special \
  --out_dir out_mc_alpha_special \
  --sweep alpha \
  --alpha-grid "1" \
  --k 500 1000 1500\
  --layout by_cap
```

```bash
python3 scripts/generate_sflcs_pl_scaled.py \
  --input_dir cap_instances_special \
  --out_dir out_pl_alpha_special \
  --sweep alpha \
  --alpha-grid "1" \
  --k 500 1000 1500\
  --layout by_cap
```

MC 和 PL 共用同一套参考随机种子（master_seed(base, cap_stem, K, D)），只要 CAP、K、D、λ/α 网格、--base-seed 一致，实例就是一一配对的。
在仓库根目录 data_set/ 下：
# MC → _bc.txt
python3 generate_sflcs_mc_scaled.py \
  --input_dir cap_instances_ \
  --out_dir out_mc_scaled \
  --k 1000 --d 5

# PL → _pl.txt
python3 generate_sflcs_pl_scaled.py \
  --input_dir cap_instances_ \
  --out_dir out_pl_scaled \
  --k 1000 --d 5

试跑示例（与 readme 一致）：

python3 generate_sflcs_mc_scaled.py \
  --input_dir cap_instances \
  --glob cap41.txt --k 100 --d 5 \
  --sweep lambda --lambda-grid 1 \
  --out_dir data/test_mc

python3 generate_sflcs_pl_scaled.py \
  --input_dir cap_instances \
  --glob cap41.txt --k 100 --d 5 \
  --sweep lambda --lambda-grid 1 \
  --out_dir data/test_pl