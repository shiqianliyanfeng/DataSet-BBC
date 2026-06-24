5.1 Test Instances and Data Generation

All instances share the same two-stage structure: first-stage location and capacity decisions, followed for each scenario $k\in K$ by a second-stage transportation problem with shortage. Section~5.1 specifies **reference** stochastic CAP instances (nominal ladder $(b_{jd},f_{jd})$, scenario draws for $h_i^k$, $c_{ij}^k$, $s_j^k$) and then defines how **demand–capacity scaling** ($\lambda$) and **first-stage cost scaling** ($\alpha$) are applied on top of that reference without resampling uncertainty (Section~5.1.2). Section~5.1.1 details the OR-Library CAP cores and the SFLCS-PL segment map.

**Second-stage uncertainty (reference instances).** All stochastic CAP extensions use the same second-stage sampling scheme. The number of scenarios satisfies $\lvert K\rvert\in\{100,500,1000\}$. Positive weights $\tilde p_k$ are drawn independently from a continuous distribution and normalized to probabilities $p_k:=\tilde p_k/\sum_{\kappa\in K}\tilde p_\kappa$. Conditional on $k$, three **independent** random components are drawn. Nominal means $\{\mu_i\}$ and nominal unit transportation costs $\{c_{ij}\}$ are taken from the CAP tables (Section 5.1.1).

1. **Facility availability.** Draw $s_k\sim \mathrm{Unif}[0.6,1.0]$, then, independently for each $j\in J$, draw $s_j^k\in\{0,1\}$ with $\Pr(s_j^k=1)=s_k$. The parameter $s_j^k$ scales effective installed capacity at $j$ in scenario $k$ (Section 3).
  
2. **Customer demand.** Each customer $i$ has nonnegative mean $\mu_i$ from the CAP file. Draw $\mathrm{CV}_i\sim \mathrm{Unif}[0.05,0.35]$ once per customer. Scenario demand is
  

$$
h_i^k \sim \mathcal{N}\bigl(\mu_i,\;\mu_i\cdot \mathrm{CV}_i\bigr),
$$

truncated below at zero if necessary so that $h_i^k\ge 0$.

3. **Transportation costs.** Draw $t_k\sim \mathrm{Unif}[0.6,1.0]$, then independently draw $t_{ij}^k\in\{0,1\}$ with $\Pr(t_{ij}^k=1)=t_k$ for each ordered pair $(i,j)$. Let $c_{ij}$ denote the nominal unit transportation cost from the CAP table. The scenario cost is

$$
c_{ij}^k :=
\begin{cases}
c_{ij}, & t_{ij}^k=1,\\
M, & t_{ij}^k=0,
\end{cases}
$$

where the shortage penalty coefficient $q$ and the link big-$M$ coincide, $M=q$, with

$$
q := 10\max_{i\in I,\,j\in J} c_{ij}
$$

computed from **nominal** $\{c_{ij}\}$ before masking.

In summary, SFLCS-MC and SFLCS-PL differ only in the first-stage capacity model; the second-stage uncertainty specification is identical for a given reference draw. Section~5.1.1 completes the ladder and segment construction; Section~5.1.2 explains how **scaled** instances used in Section~5.3 are derived from that reference.

### 5.1.1 Modified OR-Library CAP Benchmark Instances

**SFLCS-MC.** The first family adapts the classic **capacitated facility location problem (CFLP)** instances **cap101–cap136** from the OR-Library (Beasley, 1990). These instances represent a well-accepted historical benchmark for capacitated location with fixed costs, and we use them to verify model correctness and solution quality under controlled extensions.

Each deterministic CAP instance is extended to a two-stage stochastic FLCS instance with multiple capacity levels. Scenario-wise demand, availability, and link costs are drawn exactly as in the specification at the beginning of Section 5.1, using CAP demands as $\{\mu_i\}$ and CAP unit costs as $\{c_{ij}\}$.

The original single capacity becomes the highest level. Lower levels follow the recursive scaling rule from Contreras et al. (2012):

$$
b_{jd} = 0.7\, b_{j,d+1},\quad d=1,\dots,\lvert D\rvert-1.
$$

The original fixed cost is assigned to the highest capacity level. Lower-level costs follow

$$
f_{jd} = 0.9\, f_{j,d+1},\quad d=1,\dots,\lvert D\rvert-1,
$$

reflecting economies of scale.

Scenario counts $\lvert K\rvert$ and normalized probabilities $\{p_k\}$ follow Section 5.1. The penalty $q$ and link big-$M$ are computed from the nominal CAP coefficients $\{c_{ij}\}$ as in that specification, so $q=10\max_{i,j}c_{ij}$ and $M=q$.

All extended instances satisfy feasibility: valid probability distributions, non-negative demands and costs, mutually exclusive capacity selection per facility, and consistent scenario-wise data.

**SFLCS-PL (CAP family).** SFLCS-PL instances use the formulation of Section 3.3 and are paired one-for-one with the SFLCS-MC CAP files above: each open site selects at most one segment $l\in L$ via $x_j^l\in\{0,1\}$, installs continuous capacity $z_j^l\in[Z_j^{l,\min},Z_j^{l,\max}]$, and pays first-stage cost in the flat-file form $u_j\bigl(f_j^l x_j^l + v_j^l z_j^l\bigr)$ (coefficients $(f_j^l,v_j^l)$ below). The second-stage data match the paired SFLCS-MC file; only the first-stage encoding of capacity changes.

For **CAP-based** inputs, the ladder $(b_{jd},f_{jd})$ is exactly as in the SFLCS-MC paragraph above. Nominals $(\mu_i,c_{ij})$ are read from the CAP tables. We use $\lvert D\rvert\in\{5\}$ in the reported experiments: if $\lvert D\rvert=1$, only the top tier $(b_{j,\lvert D\rvert},f_{j,\lvert D\rvert})$ is active; if $\lvert D\rvert=5$, the full five-level ladder implied by the recursions is retained.

**Segment map.** Index segments by $l=d$ with $\lvert L\rvert=\lvert D\rvert$, and set

$$
Z_j^{d,\max}:= b_{jd},\qquad Z_j^{d,\min}:= b_{j,d-1}\ (d\ge 2),\qquad Z_j^{1,\min}:=0,
$$

with $b_{j0}:=0$. Any feasible $z_j^d$ in this interval preserves the same upper envelope of deliverable capacity as tier $d$ in SFLCS-MC, and choosing $z_j^d=b_{jd}=Z_j^{d,\max}$ reproduces the discrete-tier capacity of SFLCS-MC at $j$.

**Piecewise linear construction cost (anchors $(b_{j,d-1},f_{j,d-1})$ and $(b_{jd},f_{jd})$).** When generating SFLCS-PL test instances, on each segment $l=d$ identify the horizontal axis with installed capacity $z\in[Z_j^{d,\min},Z_j^{d,\max}]=[b_{j,d-1},\,b_{jd}]$ (again $b_{j0}:=0$). The discrete ladder supplies two anchor points $(b_{j,d-1},f_{j,d-1})$ and $(b_{jd},f_{jd})$ in the $(\text{capacity},\;\text{discrete investment})$ plane. The segment investment is taken **affine in $z$** on this interval and forced to pass through both anchors. Matching the code layout $u_j(f_j^l x_j^l+v_j^l z_j^l)$ at $x_j^l=1$ gives, for every $j$ and $d=1,\dots,\lvert D\rvert$ (with $l=d$), whenever $b_{jd}>b_{j,d-1}$,

$$
v_j^l := \frac{f_{jd}-f_{j,d-1}}{u_j\,(b_{jd}-b_{j,d-1})},\qquad
f_j^l := \frac{f_{j,d}}{u_j}-v_j^l\,b_{j,d},
$$

so that $u_j\bigl(f_j^l+v_j^l b_{jd}\bigr)=f_{jd}$. For the lowest segment $d=1$, use $(b_{j0},f_{j0})=(0,0)$ if the ladder does not define $f_{j0}$, so the line joins $(0,0)$ to $(b_{j1},f_{j1})$. If $\lvert D\rvert=1$, only the top tier is active: set $Z_j^{1,\min}=0$, $Z_j^{1,\max}=b_{j,\lvert D\rvert}$, and join $(0,0)$ to $(b_{j,\lvert D\rvert},f_{j,\lvert D\rvert})$ unless another lower anchor is specified. **Remark.** A modelling shortcut is $v_j^l\equiv 0$ with $f_j^l=f_{jd}/u_j$ (a flat fee on the chosen segment); that generally **does not** pass through both anchor points $(b_{j,d-1},f_{j,d-1})$ and $(b_{jd},f_{jd})$ as an affine function of $z$ on $[b_{j,d-1},b_{jd}]$, except in degenerate cases.

### 5.1.2 Reference instance and scaling overlays ($\lambda$, $\alpha$)

The experiments in Section~5.4 are organized around **two scaling levers** aligned with Section~4.6. All levers start from a single **reference** stochastic instance per triple $(\text{CAP core},\lvert K\rvert,\lvert D\rvert)$: facility sets, nominal $\{c_{ij}\}$, ladder $(b_{jd},f_{jd})$, and one independent draw of $\{s_j^k\}$, $\{h_i^k\}$, and $\{c_{ij}^k\}$ as in Section~5.1. SFLCS-PL coefficients $(f_j^l,v_j^l)$ are computed from the **reference** anchors $(b_{j,d-1},f_{j,d-1})$ and $(b_{jd},f_{jd})$ in Section~5.1.1.

**Demand–capacity scaling ($\lambda>0$).** For each $\lambda$ in a finite grid $\Lambda$ (e.g., $\{0.1,1,10,100\}$), build an instance that is identical to the reference except

$$
h_i^k \leftarrow \lambda\, h_i^k,\qquad b_{jd}\leftarrow \lambda\, b_{jd}\qquad\forall i,j,k,d.
$$

All fixed charges $f_{jd}$, unit transportation coefficients $c_{ij}^k$, penalty $q$, and availability indicators $s_j^k$ stay at their reference values. For **SFLCS-PL**, update segment bounds to the scaled ladder,

$$
Z_j^{d,\max}:=\lambda\, b_{jd},\qquad Z_j^{d,\min}:=\lambda\, b_{j,d-1}\ (d\ge 2),\qquad Z_j^{1,\min}:=0,
$$

with $b_{j0}:=0$, and **keep** $(f_j^l,v_j^l)$ at their reference values so that only throughput and demands move—exactly the extensive-form template of Section~4.6.1 for which Lemmas~1–2 are stated.

**First-stage cost scaling ($\alpha>0$).** For each $\alpha$ in a finite grid $\mathcal{A}$, build an instance identical to the reference except

$$
f_{jd}\leftarrow \alpha\, f_{jd}\qquad\forall j,d.
$$

Demands $h_i^k$, capacities $b_{jd}$, second-stage costs $c_{ij}^k$, penalty $q$, and $s_j^k$ are unchanged. For **SFLCS-PL**, recompute every $(f_j^l,v_j^l)$ from Section~5.1.1 using the **scaled** anchor charges $(\alpha f_{j,d-1},\alpha f_{jd})$ with the **same** breakpoints $(b_{j,d-1},b_{jd})$; then both intercept and slope of each affine segment pick up the factor $\alpha$, which matches multiplying the entire discrete ladder by $\alpha$ before embedding it in the PL file.

**Isolation and reproducibility.** Fix a master RNG seed per $(\text{CAP core},\lvert K\rvert,\lvert D\rvert)$ before drawing the reference; reuse that draw for every $(\lambda,\alpha)$ so that table rows differ only through the scaling map. $\lambda$-sweeps and $\alpha$-sweeps are generated as **separate** families (do not apply both maps simultaneously unless a crossed design is explicitly reported). For checks of Theorem~1, export the pair $(\lambda,\alpha)$ with $\alpha=1/\lambda$ from the **same** reference. For **Tables 5–6**, we reuse a **subset of rows** from the demand–capacity grids in **Tables 1 and 3** (same files, selected $\lambda\in\Lambda^\star\subset\Lambda$); by Theorem~1 we **do not** rerun a parallel representative grid in $\alpha$, because the first-stage scaling axis is equivalent to the demand–capacity axis up to reciprocal reparameterization (Section~4.6.3).