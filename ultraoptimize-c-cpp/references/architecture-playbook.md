# Architecture and tool playbook

Choose tools based on the actual deployment platform; do not install or invoke every tool by default.

## Identify target
Record CPU model/microarchitecture, ISA features, core topology, cache/NUMA, OS/kernel, compiler/version, build system, and deployment CPU range.

Useful Linux commands:
```bash
uname -a
lscpu
cat /proc/cpuinfo
gcc --version
clang --version
cmake --version
```

## Compiler diagnostics
- GCC: `-fopt-info-vec-optimized -fopt-info-vec-missed`; `-S` for assembly.
- Clang: `-Rpass=loop-vectorize -Rpass-missed=loop-vectorize -Rpass-analysis=loop-vectorize`; `-S`.
- MSVC: `/O2`; use `/arch:` only when compatible with deployment CPU requirements; inspect disassembly/listings.
- LTO/PGO can help whole-program workloads; measure with production-like profiles and account for build/deployment constraints.

## Candidate tools
| Need | Tools |
|---|---|
| Linux profiling/counters | `perf stat`, `perf record`, `perf report`, `perf c2c` |
| Intel CPU analysis | VTune, Advisor, `llvm-mca` with matching model |
| AMD CPU analysis | AMD uProf, `perf` |
| Windows | Visual Studio Profiler, WPR/WPA, VTune/uProf |
| macOS | Instruments |
| GPU execution | Nsight Systems/Compute when GPU code is in scope |
| Assembly | `objdump`, `llvm-objdump`, Compiler Explorer |

`llvm-mca` is a static model, not a hardware benchmark. Compiler Explorer is for isolated experiments; validate in the real build.

## SIMD families
- x86-64: SSE2/SSE4.x, AVX, AVX2, AVX-512 and vendor extensions.
- AArch64: NEON/Advanced SIMD; SVE/SVE2 only on supported CPUs.
- RISC-V: vector extensions only where hardware, compiler, and deployment support them.

Prefer compiler auto-vectorization first. For multi-generation deployment, keep a baseline implementation and use safe runtime dispatch. x86 AVX-family dispatch must account for OS extended-state support as well as CPU feature bits.

## Threading
Prefer the existing project runtime. Candidates include `std::thread`, OpenMP, oneTBB, and established task runtimes. Measure scaling, task granularity, synchronization, false sharing, NUMA, bandwidth, and oversubscription. Pinning is not a universal optimization.
