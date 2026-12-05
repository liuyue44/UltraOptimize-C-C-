# Universal Embedded Linux, Edge SoC & HIL Pipeline Playbook

Use this vendor-agnostic playbook for **any** Embedded Linux board/SoM/edge box (ARM32/64, RISC-V, LoongArch, MIPS, x86) and any SDK, sensor, SDR, camera, or industrial hardware-in-the-loop (HIL) pipeline.

## 1. Six-layer universal Linux board discovery

Run `sh scripts/probe_target.sh` on the target (or from Windows/macOS via CRLF-safe `ssh user@board "tr -d '\r' | sh -s -- --json" < scripts/probe_target.sh`; works on Python-less BusyBox/Buildroot/Yocto/OpenWrt) rather than relying on board-brand folklore:

1. **Identity & ISA:** `/proc/device-tree/model`, `compatible`, `uname -m`, `/proc/cpuinfo` (`neon`, `asimddp`, `sve`, `rv64gcv`, `lasx`).
2. **Core clusters, pipeline class & SMP IRQ layout:** `cpufreq/policy*/{related_cpus,cpuinfo_max_freq}`, `cpu*/cache/index*`, and `/proc/interrupts`.
   - *In-order cores* (e.g. Cortex-A35/A53/A55, C906, X60): stall hard on cache misses, unaligned loads, and serial chains → flatten pointers, tune `-mcpu=`, fuse loops, unroll 2–4 accumulators.
   - *Asymmetric clusters & dual/quad-core SMP:* Pin latency/DSP threads to fast or dedicated cores (`taskset -c <cpus>`; if BusyBox lacks `taskset`, use a tiny `sched_setaffinity(2)` / `pthread_setaffinity_np` helper) and steer Ethernet/SPI/USB/DMA IRQs + `NET_RX/TX` softIRQs onto housekeeping `CPU0`.
3. **CPU, interconnect & GPU dynamic clocks:** Check **both** `cpufreq/policy*/scaling_governor` **and** `/sys/class/devfreq/*/{governor,cur_freq}`—dynamic DDR (`dmc_ondemand`/`simple_ondemand`) or SoC GPU (`nvhost_podgov`) governors cause 30–60% bandwidth/latency swings (static `userspace` engines like `nvjpg` are benign).
4. **Thermals & throttling:** `/sys/class/thermal/thermal_zone*/{type,temp}` (guarding `-EAGAIN` on powered-down domains), `hwmon`, `dmesg`. Use interleaved ABBA runs (`uopt.py bench`) on passive-cooled boards.
5. **Standard offload & zero-copy nodes:** `/dev/dma_heap/*` (`DMA-BUF`), `/dev/video*` (`v4l2-ctl --list-devices` M2M codecs/scalers), `/dev/dri/renderD*`, `/dev/nvgpu/igpu*/ctrl` & `/dev/nvhost-ctrl*`, `/sys/bus/iio/devices/*`, `/dev/uio*`, `/sys/class/fpga_manager/*`, and `/dev/*` 2D/VPU/NPU nodes.
6. **Storage & RT kernel:** `/sys/block/*` (`mmcblk` SD/eMMC vs `nvme` vs `mtd`), `/sys/kernel/realtime` (`PREEMPT_RT`), `/sys/devices/system/cpu/isolated`.

## 2. Zero-copy Linux I/O, buses & `PREEMPT_RT`

- **`DMA-BUF` zero-copy:** Pass `DMA-BUF` fds (`VIDIOC_EXPBUF`, `V4L2_MEMORY_DMABUF`, DRM PRIME) across capture → 2D scaler/GPU/NPU/FPGA → encoder instead of user-space `memcpy`. **Trap:** CPU reads from uncached/write-combined `mmap` buffers are **10x–50x slower** than cached RAM—use `DMA_BUF_IOCTL_SYNC` on cached mappings or keep CPU hands off.
- **High-rate buses & socket/USB sysctls:** Use `libiio` kernel DMA ring buffers (`iio_device_create_buffer`) instead of sysfs polling; batch `/dev/spidev*` segments via single `ioctl(fd, SPI_IOC_MESSAGE(N), ...)`; batch `SocketCAN` via `recvmmsg`/`sendmmsg`. Always check `/proc/sys/net/core/{rmem_max,wmem_max}` (embedded Linux often defaults to `~176 KiB`, silently clamping `SO_RCVBUF`/`SO_SNDBUF` and blocking burst `sendmsg`), set `tcp_slow_start_after_idle=0` for periodic burst streams, and raise `/sys/module/usbcore/parameters/usbfs_memory_mb` (default `16 MiB` throttles USB3 SDR/camera URBs).
- **Flash storage & RT spikes:** SD/eMMC `fsync`/GC stalls block **50–500 ms**—buffer in a bounded RAM ring/`tmpfs` and flush asynchronously. For real-time loops: verify jitter via `cyclictest --mlockall -p 80 -i 200 -d 0`, call `mlockall(MCL_CURRENT | MCL_FUTURE)` after pre-allocation, bind `SCHED_FIFO` threads to `isolated` cores, and steer unrelated IRQs (`/proc/irq/*/smp_affinity_list`) away.

## 3. Vendor SDK, FFI & HIL streaming `Hard Gate`s

Map the full chain (`Device → Bus → Driver/DMA → SDK/FFI Adapter → Bounded Queue → Pipeline → Sink`) before optimizing an inner kernel:
- **ABI isolation:** Wrap vendor C++ SDKs behind a thin adapter; use `extern "C"` opaque handles across toolchains/Rust FFI (`bytemuck::try_cast_slice` for safe zero-copy); batch coarse slices across Go `cgo` (never per-sample!).
- **Streaming integrity & multi-round state `Hard Gate`:** Faster block processing that silently drops samples or grows an unbounded queue is a **failure**. Require `dropped_samples == 0` (or explicit spec), bounded queue high-water marks, backpressure testing, aligned clock domains (never subtract raw device ticks from host `CLOCK_MONOTONIC` without clock sync), and **`>= 3` consecutive multi-round transitions** when using hardware fast-lock profiles or direct register writes (catches desyncs between hardware registers and cached Linux clock/driver state on round >= 2).
- **Live-hardware safety:** Verify exact device identity; avoid concurrent process contention; **default to read-only / receive-only**—never transmit RF, actuate motors/power stages, retune hardware, reset buses, or flash firmware without explicit user permission. Always report both **`Evidence Tier`** (`Cross-Built` | `Host-Simulated` | `Target-Measured`) and **`Workload Mode`** (`Synthetic` | `Replay` | `Live-IO`).
