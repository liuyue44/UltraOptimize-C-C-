# Bottleneck, Profiler & Cross-ISA Triage

## 1. Platform profiler & codegen matrix

| Platform / Need | First-choice diagnostic command / tool |
|---|---|
| Linux CPU & PMU | `perf stat -r 5 -d ./app`, `perf record -g -- ./app && perf report` |
| Linux contention / NUMA | `perf c2c record -- ./app && perf c2c report --stdio` (`HITM` false sharing), `perf sched latency`, `numactl --hardware` |
| Windows ETW & CPU | `wpr -start GeneralProfile -start CPU -start CSWITCH` -> **WPA**, Visual Studio Profiler, VTune / AMD uProf |
| macOS (Intel / M-series) | `xcrun xctrace record --template 'Time Profiler' --launch -- ./app` (**Instruments**) |
| Struct layout & padding | C/C++: `pahole ./bin`; Go: `fieldalignment ./...`; Rust: `cargo rustc -- -Zprint-type-sizes` |
| Heap & allocation churn | C/C++: `heaptrack ./app`; Rust: `dhat`; Go: `go tool pprof -alloc_space mem.pprof` |
| Static pipeline model | `llvm-mca -mcpu=<exact-cpu>` (assumes **100% L1 hits**—never treat as a substitute for hardware runs!) |

## 2. Bottleneck signature -> Speed-of-Light check, traps & fixes

| Bottleneck class | Signature & Speed-of-Light metric | Counter-intuitive traps & primary fixes |
|---|---|---|
| **Memory-bandwidth / cache bound** | Low IPC (`< 1.0`), high `LLC-load-misses` / `dTLB-load-misses`; track `achieved GB/s` vs STREAM DRAM BW | **Trap:** Adding AVX/NEON intrinsics to DRAM-stalled loops yields ~0% gain; 4 KiB microbenchmarks hide 64 MiB working-set cache misses.<br>**Fix:** Fuse multi-pass loops, narrow types (`f64->f32->i16`), split hot/cold struct fields, pair `AoS -> SoA` with SIMD, tile for L1/L2, avoid blind software prefetching. |
| **Compute / port bound** | High IPC, low cache misses, hot ALU/FMA/div/branch ops; track **`CPE = cycles/element`** vs port peak | **Trap:** Shorter instruction count runs slower when one accumulator serializes 4-cycle FMA latency; `16x` unrolling/heavy LTO inlining wins microbenchmarks but **thrashes L1 I-Cache (`icache-load-misses`)** in full binaries.<br>**Fix:** Reuse SIMD/math libs, unroll 2–4 accumulators, hoist reciprocals, guard `Small` inputs in `Input Envelope` with scalar fast path. |
| **Tail latency / jitter (`p99/p99.9`)** | High `context-switches`, `page-faults`, mutex/GC/runqueue spikes | **Trap:** Closed-loop load tests hide overload (coordinated omission); CAS lock-free queues under heavy contention lose via cache-line storms; **busy-spin polling cuts µs latency in 5s runs but doubles wattage and triggers thermal throttling on passive SBCs/laptops**.<br>**Fix:** Zero hot-path allocs/logging/syscalls, `64B`/`128B` atomic padding, bounded queues + backpressure, adaptive hybrid wait/backoff. |
| **Multi-core scaling wall** | Speedup flattens well below core count | **Trap:** Parallelizing unoptimized scalar code saturates DRAM bandwidth early and hides easy `4x` 1-thread wins.<br>**Fix:** Optimize 1-thread `CPE` first; batch across channels/FFI/`ioctl`; shard state per worker; fix `perf c2c` false sharing and first-touch NUMA placement. |

## 3. Cross-architecture ISA & SIMD dispatch guardrails

- **Never ship `-march=native` / `-C target-cpu=native` / `GOAMD64=v4` in multi-machine binaries** (`SIGILL` on older CPUs). Pair baseline (`x86-64-v1` SSE2 or `x86-64-v3` AVX2+FMA) with runtime dispatch (`Highway`, `target_clones`, `pulp`, `is_x86_feature_detected!`) verifying both CPUID and OS `XSAVE`.
- **x86-64 AVX-512:** Older Intel Skylake-X/Cascade Lake cores downclock frequency on heavy 512-bit code; AMD Zen 4/5 and newer Intel cores do not—always measure target silicon.
- **AArch64:** `ARMv8.0-A` guarantees 128-bit `NEON`; check `dotprod`/`fp16`/`i8mm` on `ARMv8.2+` (Cortex-A55/A76, Graviton, Apple Silicon `Accelerate`/`vDSP`). Gate `SVE/SVE2` behind `hwcap`.
- **RISC-V:** Never mix ratified **`RVV 1.0`** (`v`) with incompatible pre-1.0 **`XTheadVector` (`RVV 0.7.1`)** on older XuanTie C906/C910 boards; guard `Small` `Input Envelope` slices against vector setup overhead.
