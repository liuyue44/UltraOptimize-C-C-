---
name: ultraoptimize
description: Performance engineering for C, C++, Rust, and Go across servers, desktops, Embedded Linux boards/SoCs, and bare-metal/RTOS MCUs or DSPs. Use when profiling, benchmarking, cutting tail latency/jitter, boosting throughput, reusing SIMD/hardware libs, tuning memory/GC/Flash/SRAM, reverse-optimizing C/C++/Rust from assembly, or tuning SDK/DMA/HIL pipelines. Not for syntax Q&A or UI styling.
---

# UltraOptimize

Optimize **C, C++, Rust, and Go** across cloud/desktop CPUs, Embedded Linux SoCs, and MCUs/DSPs. **Constrain verification rigor, never cage strategy:** let measured bottlenecks dictate the fix.

## 1. Hard invariants vs situational strategy

### Hard invariants (always hold)
1. **Evidence & causal coherence.** Follow profiler, counter, trace, or codegen facts (I/O, IPC/network, locks, math); never force SIMD, libs, or `SoA` onto unrelated bottlenecks. Wall-time wins must match physical deltas (`allocs/op`, `cache-misses`, syscalls, `insns`).
2. **Lock a `Hard Gate` first.** Run tests/sanitizers or build a **`Pinned Baseline Gate`** (golden snapshot + tolerances). Preserve `git status`; keep live hardware read-only.
3. **Honesty, `Epsilon Dominance` & risk margin.** Tag **`Evidence Tier`** (`Cross-Built` | `Host-Simulated` | `Target-Measured`) and **`Workload Mode`** (`Synthetic` | `Replay` | `Live-IO`). Reject `Hard Gate` failures; use **`Epsilon Dominance`** (`--epsilon`, `--primary`) for **`Pareto Optimal`** picks. Require `>= 10%` (`--risk-margin`) before high-risk `unsafe`/intrinsics/lock-free code displaces a safe design unless needed for a hard deadline.

### Situational heuristics (adapt to context)
- **Capability & Amdahl:** Probe CPU/clusters, clocks, thermals, socket/USB caps, and offload nodes via `scripts/`. Check $S_{\max}=1/(1-p)$; pre-build `Synthetic` inputs outside timed loops.
- **Adaptive `Input Envelope`:** Cover `Small/Typical/Large` (`n < K` dispatch if `Large` hurts `Small`; fixed if constant) **and** distributions (skew/collisions, random branches, bursts).
- **Menu (jump to root cause; pair Enabling + Payoff):**
  - *0. Reframe:* Shift to compile/init (`constexpr`/`const fn`/LUTs), incremental updates, early-exit, or lazy-parse.
  - *1. Work, I/O & libs:* Cut extra passes/syscalls/unbatched FFI/`cgo`/`ioctl`. Reuse SIMD/DSP/math/codec libs or DMA/2D/VPU/GPU/NPU blocks **when** license, ABI, size, and scale fit; inline for tiny sizes or Flash/zero-dep caps.
  - *2. Layout & zero-alloc:* Contiguous arrays, hot/cold splits, AoS-to-SoA, TCM/IRAM, `mmap`/`DMA-BUF`, scratch/ring pools, loop fusion, single boundary check.
  - *3. Codegen & parallel:* Fix C/C++/Rust spills, aliased reloads, bounds checks, and `volatile` MMIO in source (Go: `-gcflags="-m=2"` escapes/BCE); LTO/PGO (mind I-Cache); portable SIMD, queues, circular DMA; intrinsics/ASM last.

## 2. `Execution Track` (`Active Context Budget`: `<= 3` refs, `<= 18 KB`)

- **`Track A` (Codegen/Footprint):** Hot symbol, missed SIMD, spills, bounds checks, escapes, or Flash -> `uopt.py asm`/`elf` -> fix -> verify diff.
- **`Track B` (Iterative):** Speedup -> `uopt.py probe` -> Profile & `Hard Gate` -> baseline -> candidate + sanitizers/`-race`/Miri -> `bench`/`pareto`.
- **`Track C` (SBC/MCU/HIL):** Board/MCU/SDK -> `probe_target.sh` or 5-axis MCU -> map bus/DMA/SDK -> read-only + multi-round soak + `Evidence Tier` x `Workload Mode`.

## 3. CLI tools (`scripts/`, zero deps, `--format` `--out`)

- `python scripts/uopt.py <probe|bench|elf|asm|pareto>` — `probe`; `bench` (`Hard Gate`+**ABBA**+`GB/s`, `--pre-*`, `--metric-regex`/`--metric`); `elf` (ELF/PE/Mach-O & `__aeabi_*`); `asm` (cross `e_machine`, `nm -S` slice, spill/SIMD/`panic_bounds_check`); `pareto` (`Epsilon Dominance`+risk margin).
- `sh scripts/probe_target.sh [--json]` — POSIX `/bin/sh` probe (`tr -d '\r'` via SSH).

## 4. Reference router (pick `<= 3`)

- [measurement-contract.md](references/measurement-contract.md) — Amdahl/SoL/CPE, `Input Envelope`, `Pinned Baseline Gate`, `Epsilon Dominance`.
- [bottleneck-and-isa-triage.md](references/bottleneck-and-isa-triage.md) — Profilers, SIMD, I-Cache/thermal & memory traps.
- [c-cpp-playbook.md](references/c-cpp-playbook.md) — C/C++ libs, flags, aliasing/UB, sanitizers.
- [rust-playbook.md](references/rust-playbook.md) — Crates, `criterion`/`dhat`, BCE, `no_std`, Miri.
- [go-playbook.md](references/go-playbook.md) — `benchstat`/`pprof`/`trace`, escapes, BCE, `cgo`.
- [asm-register-feedback-playbook.md](references/asm-register-feedback-playbook.md) — Assembly -> source fixes & `volatile`.
- [embedded-mcu-playbook.md](references/embedded-mcu-playbook.md) — 5-axis MCU, cycles, soft-double, DMA.
- [linux-sbc-and-hil-playbook.md](references/linux-sbc-and-hil-playbook.md) — 6-layer Linux, sysctls, `DMA-BUF`, HIL.

## 5. Reporting & stopping

Report `Evidence Tier`, `Workload Mode`, counter coherence, metrics + CI, `Hard Gate`, SoL %/`CPE`, and commands. Stop near `75-85%` ceiling, inside `--epsilon`, or on `Pareto Optimal` pick.
