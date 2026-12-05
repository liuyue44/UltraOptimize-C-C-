# Assembly & Register-Level Reverse Optimization (C, C++, Rust)

Read generated assembly on measured hot symbols (`python scripts/uopt.py asm <bin_or_s> --symbol <fn>`), diagnose exact codegen/register pathologies, and **fix them in clean C, C++, or Rust source** so GCC/Clang/MSVC/`rustc` emits optimal machine code without brittle inline assembly. *(In Go, fix `-gcflags="-m=2"` heap escapes and BCE first.)*

## 1. Eight assembly/register pathologies → source-level fixes

| # | Assembly / register signature | Root cause | Clean C / C++ / Rust source rewrite |
|---|---|---|---|
| **1** | **Stack spills in loop:** `[rsp+0x28]`, `[sp, #16]` loads/stores inside backward jump | Live scalars/vectors exceed GPRs (16 x86/ARM32, 31 ARM64/RV) or vector regs | Narrow variable scopes; split mega-loops into 2 L1-resident passes; lower `#pragma unroll` (4x beats 16x when spilling); pass `<=2`-word structs by value. |
| **2** | **Loop-invariant reloads:** `ldr`/`mov` of `cfg->gain` or `self.len` every iteration after storing `out[i]` | Compiler cannot prove `out[i]` store does not alias `cfg`/`self` | Hoist invariant fields/lengths into `const`/`let` locals before loop; add `restrict` (`__restrict`) in C/C++; keep `&mut` slices disjoint (`split_at_mut`) in Rust. |
| **3** | **Bounds-check jumps:** `cmp` + `jae`/`b.hs` to `panic_bounds_check` / `__throw_out_of_range` | Per-element index safety check blocks vectorization & unrolling | Assert/reslice once upfront (`let out = &mut out[..inp.len()];`); use `chunks_exact(N)` + `zip`; mask power-of-two ring indices `buf[i & (CAP - 1)]` (zero `unsafe`). |
| **4** | **Width mismatch ops:** `movsxd`/`sxtw` on 64-bit indexing; `r2:r3` register pairs + `adc` on 32-bit MCUs | Signed `int` index on 64-bit targets; accidental `uint64_t`/`u64` on 32-bit cores | Use unsigned `size_t`/`usize` indices on 64-bit CPUs; use native `uint32_t`/`u32` counters and masks on 32-bit MCUs (`Cortex-M`, `RV32`). |
| **5** | **Serial FMA/ALU chain:** `vfmadd` / `fmla` repeatedly reads & writes single `ymm0`/`v0` register | 4–5 cycle FMA latency stalls parallel execution ports | Declare 2–4 independent accumulators (`acc0..acc3`) in source and sum after loop (confirm float reassociation tolerance). |
| **6** | **Mispredicted short jumps:** data-dependent `cmp` + `jg`/`b.gt` over 1–2 ALU ops | Unpredictable input distribution stalls pipeline | Rewrite as branchless ternary / `min` / `max` / `select_unpredictable` and re-check `uopt.py asm` for `cmov`/`csel`/`vpblendvb` (keep real branch if >99% predictable!). |
| **7** | **Slow `div` or soft-FP calls:** `div`/`udiv` in loop, or `bl __aeabi_dmul` / `__udivdi3` | Missing `f` suffix (`0.5` vs `0.5f`), `sin()` vs `sinf()`, or runtime integer modulo | Use `f32` literals/math + `-Wdouble-promotion`; hoist loop-invariant `1.0f / d`; replace variable `%` with power-of-two mask or Lemire `fastmod`. |
| **8** | **SIMD gather / lane-extract:** `vpgatherdd` or `vmovd`/`umov` packing around math | Interleaved `AoS` struct mixes hot & cold fields | Restructure hot fields into contiguous `SoA` (or 2/4-channel layout matching ARM NEON `ld2`/`ld4`) so compiler emits unit-stride vector loads. |

## 2. Hardware MMIO & `volatile` register coalescing

Every `volatile` (`read_volatile`/`write_volatile`) access forces a literal bus instruction that compilers **cannot** merge or cache in a GPR:

- **Bad (3 slow APB/AHB read-modify-write bus stalls):**
  `TIM1->CR1 &= ~CEN; TIM1->CR1 |= ARPE; TIM1->CR1 |= URS;` → emits 3×(`ldr` → `orr/bic` → `str`).
- **Good (1 bus read + 1-cycle GPR math + 1 bus write, when datasheet allows combined update):**
  ```c
  uint32_t cr1 = TIM1->CR1;
  TIM1->CR1 = (cr1 & ~CEN) | ARPE | URS; // Rust svd2rust: single .modify(|r, w| ...) closure!
  ```
- **Write-only atomic set/clear registers:** Write `=` (never `|=`) to `BSRR` / `GPIO_OUT_SET` / `W1C` IRQ status registers—saves the bus read and avoids RMW interrupt races.
- **Hardware barriers:** `volatile` orders compiler output only, **not** silicon buses/DMA; place `__DMB()`/`__DSB()` or `atomic_thread_fence` explicitly at DMA/ring handoffs.

## 3. Last-resort gate for intrinsics / inline `asm!`

Drop to raw intrinsics or `asm!` **only** after source-level fixes and portable SIMD (`Highway`, `pulp`) fail to emit specialized instructions (`CLMUL`, `pshufb`/`tbl`, saturating DSP ops, hardware `CRC32`, cycle CSRs), keeping a tested scalar fallback.
