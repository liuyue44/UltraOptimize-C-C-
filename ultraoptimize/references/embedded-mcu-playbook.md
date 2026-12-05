# Universal Microcontroller (MCU), DSP & Bare-Metal/RTOS Playbook

Classify **any** bare-metal or RTOS target (`FreeRTOS`, `Zephyr`, `RT-Thread`, `ThreadX`, `Embassy`) across **ARM Cortex-M/R, RISC-V, Xtensa, C2000, TriCore, RX/RA** along **five capability axes** before editing code.

## 1. Five capability axes to inspect first

1. **Arithmetic hardware:** Integer-only (`no FPU`) vs Single-Precision FPU (`FPv4-SP`/`RV32IMFC`) vs Double FPU vs SIMD/DSP/Math blocks (`ARM DSP`/`Helium MVE`, `RISC-V P/V`, `Xtensa PIE`, hardware `CORDIC`/`FMAC`/`TMU`/`CRC`).
2. **Code execution path:** Zero-wait TCM/SRAM vs internal wait-stated Flash (prefetch/ART) vs external QSPI/OctoSPI XIP Flash.
3. **Cache & MPU:** Uncached SRAM vs CPU I/D-Cache requiring MPU non-cacheable DMA regions or cache-line maintenance.
4. **Bus matrix & DMA reachability:** Verify which SRAM banks DMA controllers can actually address (CPU-private TCM banks often fault or silently fail under general DMA!).
5. **Footprint envelope:** Exact Flash/ROM, static SRAM, and stack caps (`python scripts/uopt.py elf build/app.elf --flash-limit <B> --ram-limit <B>`).

## 2. Cycle-accurate, zero-stall timing

**Never time MCU loops around blocking UART `printf`/semihosting.**
- **Hardware cycle counters:** Cortex-M3/M4/M7/M33 (`CoreDebug->DEMCR |= TRCENA; DWT->CTRL |= CYCCNTENA; elapsed = DWT->CYCCNT - t0;`), RISC-V (`csrr mcycle`), Xtensa (`CCOUNT`), or free-running 32-bit timer at `f_CPU` on M0+ (mind `2^32 / f_CPU` wraparound; calibrate empty-read `t_overhead` first).
- **Non-intrusive readout:** Accumulate `{min, max, sum, count}` in SRAM and emit *outside* hot loops via **SEGGER RTT** (`NO_BLOCK_SKIP`), **Rust `defmt`**, or SWO. Verify worst-case ISR jitter with single-cycle atomic GPIO set/clear pulses on a logic analyzer/scope.

## 3. DSP libraries, fixed-point & the soft-double trap

- **Hardware-tuned libraries first:** `CMSIS-DSP`/`CMSIS-NN` (ARM), `NMSIS-DSP` (RISC-V), `ESP-DSP` (Xtensa), IQmath/TMU, or hardware `CORDIC`/`FMAC` before handwritten loops.
- **Deadly `double` promotion on single-precision FPUs (20x–100x stall):** Writing `x * 0.1` instead of `x * 0.1f` or `sin(x)` instead of `sinf(x)` pulls software double emulation (`__aeabi_dmul`, `__muldf3`). Enable `-Wdouble-promotion` and verify zero soft-double symbols via `uopt.py elf`.
- **FPU-less 32-bit cores:** Use `Q15`/`Q31` fixed-point with explicit saturation bounds, keep counters `uint32_t`/`u32`, and avoid runtime `/` or `%` in ISRs.

## 4. Flash wait-states, XIP, TCM/IRAM & footprint tuning

- Enable Flash prefetch/accelerator caches and I/D-Cache at boot.
- Relocate high-rate ISRs and tight DSP/control inner loops into **zero-wait instruction RAM** (`ITCM`, `IRAM`, `.ramfunc`, `#[link_section = ".ramfunc"]`)—critical on QSPI XIP chips where cache misses or Flash ops stall hundreds of cycles. Keep hot state/LUTs in local `DTCM`/SRAM rather than external PSRAM.
- Link with `-ffunction-sections -fdata-sections -Wl,--gc-sections` (Rust `lto = true`, `codegen-units = 1`, `panic = "abort"`), pairing global `-Os`/`-O2` with selective per-kernel `-O3` to stay inside Flash caps.

## 5. Circular DMA, D-Cache coherency & ISR rules

- **Ping-pong DMA:** Use circular DMA with Half-Transfer + Transfer-Complete IRQs for ADC/SPI/I2S/UART streams instead of per-byte/sample polling.
- **Cached-MCU DMA coherency:** Prefer an **MPU non-cacheable SRAM section** for DMA buffers. If using cacheable SRAM: align start address **and** padded size to exact cache lines (`32`/`64` B); `Clean` D-Cache before DMA TX and `Invalidate` D-Cache after DMA RX with `DSB` barriers.
- **Deterministic ISRs:** Bound ISRs to microseconds (clear flag → push to SPSC ring or notify RTOS task → exit); zero dynamic heap (`malloc`/`Box`), zero formatting, minimal `__disable_irq()` windows, and coalesced `volatile` MMIO writes.
