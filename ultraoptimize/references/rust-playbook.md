# Rust Performance Playbook

## 1. Reuse mature Rust crates first

Check battle-tested crates (verifying `no_std`, MSRV, license, and binary bloat) before writing scalar loops or `unsafe` intrinsics:

| Domain | First-choice Rust crates |
|---|---|
| FFT / DSP | `rustfft`, `realfft` (~2x real-signal speedup), `rubato` |
| Linear algebra | `faer` (pure-Rust high-speed BLAS/LAPACK), `nalgebra` (small fixed matrices) |
| Portable SIMD | `pulp` (safe runtime multi-versioning + auto-dispatch), `wide`, nightly `core::simd` |
| Parallelism & sync | `rayon`, `crossbeam` (`ArrayQueue`), `parking_lot`, `dashmap` |
| Zero-copy & arenas | `bytemuck` (`try_cast_slice`), `zerocopy`, `memmap2`, `bytes`, `bumpalo`, `smallvec`, `arrayvec` |
| Fast maps & parsing | `rustc-hash` (`FxHashMap` — **trusted keys only; use `ahash`/`foldhash` on external network inputs to prevent collision DoS!**), `rkyv` (zero-copy), `simd-json`, `sonic-rs`, `memchr`, `itoa` / `ryu` |
| Global allocators | `mimalloc`, `tikv-jemallocator` |
| Embedded (`no_std`) | `heapless`, `defmt` (zero-MCU-formatting logs), `embassy` (zero-alloc async RTOS) |

## 2. Benchmarking, profiling & codegen inspection

- **Statistical microbenchmarks:** Use `criterion` or `divan` with `std::hint::black_box(...)` on inputs and outputs; `uopt.py pareto` ingests `target/criterion/.../new/estimates.json` natively.
- **CPU & heap profiling:** Build with `[profile.profiling] inherits = "release" debug = 1`; run `cargo flamegraph --profile profiling` for CPU and `dhat` for heap allocation call stacks.
- **Assembly & LLVM IR check:** Build with `--config 'profile.release.strip=false'` (if `strip = true` is set in `Cargo.toml`) and run `cargo asm --lib crate::hot_fn --rust` or `python scripts/uopt.py asm target/release/... --symbol hot_fn` to spot residual `panic_bounds_check`, missed SIMD registers, or unexpected `memcpy` drops.

## 3. Safe zero-cost & compiler-friendly idioms

1. **Bounds-Check Elimination (BCE) without `unsafe`:**
   - Reslice or assert lengths **once** before the loop (`assert!(out.len() >= inp.len()); let out = &mut out[..inp.len()];`).
   - Prefer `chunks_exact(N)` / `chunks_exact_mut(N)` + `.remainder()` and `.iter().zip(...)` over manual `0..n` indexing so LLVM proves fixed lane widths and auto-vectorizes.
   - Mask power-of-two ring indices (`buf[i & (CAP - 1)]`).
2. **Eliminate hidden allocations & async stalls:**
   - Reuse `&mut Vec<T>` scratch buffers (`vec.clear()`) instead of allocating per call; fuse iterator chains instead of intermediate `.collect::<Vec<_>>()`.
   - Replace `format!` in hot paths with `write!(&mut buf, ...)` or `itoa`/`ryu`.
   - Offload `> 20 µs` CPU work or blocking I/O off `tokio` async workers via `rayon` or `tokio::task::spawn_blocking`.

## 4. Strict `unsafe`, FFI & release-profile `Hard Gate`s

- **Hard `unsafe` rule:** Never write `get_unchecked`, raw pointer math, or `transmute` unless safe reslicing + `chunks_exact` + `bytemuck` were tried first and `uopt.py asm` + `criterion` prove a measurable gap. Every `unsafe` block requires a `// SAFETY:` invariant comment and must pass `cargo +nightly miri test` (on host-testable logic) plus odd-tail edge tests.
- **FFI boundary:** Use `extern "C"` without unwinding across FFI (`panic = "abort"` or `catch_unwind`).
- **Portable SIMD & release tuning:** Never ship `-C target-cpu=native` to mixed hardware; use `pulp` or `is_x86_feature_detected!` / `is_aarch64_feature_detected!`. Test `lto = "thin"`/`"fat"`, `codegen-units = 1`, and `cargo pgo` (`opt-level = "s"`/`"z"` + `cargo bloat` on Flash-capped MCUs).
