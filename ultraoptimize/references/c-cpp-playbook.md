# C and C++ Performance Playbook

## 1. Reuse mature C/C++ libraries first

Evaluate battle-tested SIMD/hardware-tuned libraries (verifying license, binary size, and target ABI) before writing custom scalar loops or intrinsics:

| Domain | First-choice C / C++ libraries |
|---|---|
| FFT / DSP | `FFTW3` (`fftwf` + wisdom), `PocketFFT`, `Liquid-DSP`, `CMSIS-DSP` (MCU), `cuFFT` |
| Linear algebra | `OpenBLAS`, `BLIS`, `Eigen`, `oneMKL`, `Arm Performance Libraries` |
| Portable SIMD | `Google Highway (hwy)` (runtime dispatch + multi-ISA), `xsimd`, `SIMDe` |
| Parsing / zero-copy | `simdjson`, `yyjson` (ANSI C), `FlatBuffers` / `Cap'n Proto` |
| Formatting / logging | `fmt` / `std::format`, `quill` / `spdlog` (keep formatting off hot loops) |
| Allocators & pools | `mimalloc`, `jemalloc`, C++17 `std::pmr::monotonic_buffer_resource` |
| Concurrency / queues | `oneTBB`, `Taskflow`, `moodycamel::ReaderWriterQueue` / `ConcurrentQueue`, `boost::lockfree::spsc_queue` |
| Compression / hash | `zstd`, `lz4`, `xxHash`, `blake3` |

## 2. Compiler vectorization, assembly & PGO flags

Inspect optimized builds with debug symbols (`-O3 -g` / `RelWithDebInfo`) before touching intrinsics:

- **GCC:** `g++ -O3 -g -fopt-info-vec-optimized -fopt-info-vec-missed src/hot.cpp -c`
- **Clang:** `clang++ -O3 -g -Rpass=loop-vectorize -Rpass-missed=loop-vectorize -Rpass-analysis=loop-vectorize src/hot.cpp -c`
- **MSVC (Windows):** `cl /O2 /Zi /Qvec-report:2 /FAcs src\hot.cpp` (pass `/arch:AVX2` only when every target x86 CPU supports AVX2+FMA)
- **Disassembly:** `python scripts/uopt.py asm build/app --symbol hot_fn` or `llvm-objdump -dS --demangle`
- **LTO & PGO:** Enable `-flto` (`/GL` + `/LTCG`) for cross-TU inlining; run PGO (`-fprofile-generate` → production-representative workload → `-fprofile-use`) only with realistic inputs.

## 3. Semantics, aliasing & ABI boundaries

- **Pointer aliasing:** Qualify non-overlapping pointers with `restrict` (`__restrict` in C++) **only** when disjointness holds at every call site. Use `memcpy` for type punning (strict-aliasing safe, zero-cost register move).
- **Signed overflow & UB:** Signed overflow is UB—never rely on `int` wraparound; use `size_t` for 64-bit array indices to avoid `movsxd`/`sxtw` sign-extension instructions.
- **Containers & lifetimes:** Prefer flat contiguous memory (`std::vector`, `std::array`, `std::span`, `absl::flat_hash_map` / `boost::unordered_flat_map`) over node-allocated `std::map` / `std::unordered_map` / `std::list`. Reuse capacity via `clear()` + `reserve()`.
- **Floating-point flags:** Declare error bounds before `-ffast-math` / `/fp:fast` (breaks NaN/Inf). Safer FMA/vector unlock: `-fno-math-errno -fno-trapping-math -ffp-contract=fast`.
- **Cross-DLL / vendor SDK ABI:** Isolate third-party C++ SDKs behind a thin adapter compiled with the vendor toolchain. Across mixed-compiler shared libraries, expose an `extern "C"` opaque-handle ABI; never pass `std::vector`/`std::string` or unwind C++ exceptions across ABI boundaries.

## 4. Microbenchmarks & mandatory sanitizers

- **In-process microbenchmarks:** Use `Google Benchmark` (`benchmark::DoNotOptimize`, `benchmark::ClobberMemory`, `--benchmark_repetitions=10 --benchmark_format=json`) and pass JSON directly to `python scripts/uopt.py pareto`.
- **Safety `Hard Gate`s (run on dedicated builds, never time sanitizer binaries):**
  - Memory & UB: `-fsanitize=address,undefined -fno-omit-frame-pointer`
  - Concurrency / lock-free: `-fsanitize=thread`
  - Test odd SIMD tail lengths (`0, 1, 7, 15, 31, 33`) across both scalar fallback and specialized paths.
