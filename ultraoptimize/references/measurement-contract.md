# Measurement, Multi-Objective Optimization & Gate Contract

**Core rule:** Verification gates and causal counter checks are mandatory; optimization levers and bucket shapes are **context-adaptive** (never applied as blind ritual).

## 1. Zero-th order reframing, Amdahl ceiling & Speed-of-Light (SoL)

- **Zero-th order check (before optimizing inner loops):** Ask whether work can be (1) shifted to compile/startup time (`constexpr`/`const fn`/LUTs), (2) updated incrementally via sliding windows or dirty flags instead of full recomputation, (3) short-circuited by a cheap coarse filter (prefix/bounds/bitset), or (4) lazy-parsed only for accessed fields.
- **Amdahl ROI check (when system scope is open):** For hot-path fraction $p$, max end-to-end speedup is $S_{\max} = \frac{1}{1 - p}$. If $S_{\max}$ misses the goal, widen scope to I/O, batching, locks, or architecture; if the user explicitly targets a standalone kernel, optimize it and note $S_{\max}$.
- **Physical Speed-of-Light (SoL) & `CPE` stopping guide:**
  - *Memory-bound:* $\text{SoL}_{\text{mem}} = \frac{\text{bytes\_moved} / t}{\text{STREAM\_or\_peak\_DRAM\_BW}}$. Above `75–85%`, DRAM channels are saturated—only compression, reframing, or loop fusion can move further.
  - *Compute-bound:* Compare **`CPE = cycles / element`** against vector-port / latency limits; stop micro-tuning within ~`1.2–1.5x` of hardware floor.

## 2. Objective profile, `Input Envelope` & `Pinned Baseline Gate`

```text
Workload boundary, hot-path share (p) & open vs fixed scope:
Language / runtime & target hardware / governor / thermal state:
Evidence Tier (Cross-Built | Host-Simulated | Target-Measured) x Workload Mode (Synthetic | Replay | Live-IO):
Input Envelope — sizes (Small/Typical/Large or fixed frame) & distributions (uniform / skewed / collision / micro-burst):
Hard Gates (correctness, tolerance, 0 drops, envelope & burst bounds, SLOs, Flash/SRAM/RSS caps):
Primary objective, --epsilon deadband & complexity risk margin:
```

- **Scale × Distribution `Input Envelope`:** Test `Small / Typical / Large` when sizes vary (adding `n < K` scalar vs SIMD/library dispatch if `Large` regresses `Small`; skip multi-size buckets when hardware fixes frame length). When touching hashes, branchy fast-paths, or queues, include **skewed/adversarial keys** (e.g., non-cryptographic hash collision risk), **unsorted random branches**, and **micro-burst arrivals**.
- **`Pinned Baseline Gate` (when unit tests are absent):** Capture deterministic baseline outputs across representative + odd-tail/extreme inputs, state explicit float tolerances (`bit-exact` for ints; e.g. `rel_err <= 1e-5` for FMA/reassociation), and enforce via `--check-cmd`.
- **Coupled `Enabling + Payoff` transforms:** Evaluate structural enablers (`AoS -> SoA`, async decoupling, arena lifetime) together with their payoff step (SIMD/fusion, batched I/O) before rejecting them.

## 3. Mechanism-to-metric coherence & side-effect gates

1. **Probe overhead, stimulus isolation & causal coherence:** Measure instrumentation overhead first, and **pre-generate `Synthetic`/`Replay` inputs outside the timed window**—never let RNG/signal synthesis (which can consume >95% of wall time!) or client SSH/HTTP connection setup mask a real kernel speedup as `NOISE`. Confirm **mechanism-to-metric coherence**: an allocation fix must drop `allocs/op`; a locality fix must drop `cache-misses`; a SIMD fix must raise vector ops and drop total `insns`. Wall-time drops without matching physical counter movement indicate environmental drift or a silent logic bug!
2. **Subprocess, daemon/HIL hooks & native harnesses:** Use `uopt.py bench` (**ABBA** order, `--elements`/`--bytes-moved` for `ns/elem` and `GB/s`, `--pre-baseline`/`--pre-candidate` for untimed daemon/sysctl switching, `--metric-regex` with optional named groups like `(?P<dropped_samples>\d+)` plus `--metric [b:|c:]k=v` so `bench` JSON feeds `uopt.py pareto --gate` directly); use native harnesses (`Google Benchmark`, `Criterion`, `go test -bench`) for `< 20 ms` in-process kernels.
3. **Macro side-effects:** Guard against **L1 I-Cache code bloat** (over-unrolling/inlining) and **busy-spin thermal throttling / power spikes** on passive-cooled boards.

## 4. `Epsilon Dominance` & complexity-adjusted risk margin

`uopt.py pareto` applies **`Epsilon Dominance`** (`--epsilon`, default `0.015` = `1.5%` deadband, using $|v_B|\cdot\varepsilon$ so zero/signed metrics stay exact):
- Candidate $A$ dominates $B$ iff $A$ passes all `Hard Gate`s, is not worse beyond $|v_B|\varepsilon$ on every shared metric, and beats $B$ beyond $|v_B|\varepsilon$ on at least one metric.
- **Complexity risk margin (`risk_tier: "high"` + `--risk-margin`, default `0.10` = `10%`):** High-complexity candidates (`unsafe`, raw intrinsics/inline ASM, custom lock-free code) that beat a clean `"low"`-risk `Pareto Optimal` candidate by less than `--risk-margin` (when the `"low"`-risk candidate already passes all `Hard Gate`s) are flagged `HIGH_RISK_MARGINAL`—prefer the maintainable safe design!
