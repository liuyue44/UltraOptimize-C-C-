# Interface integration and hardware-in-the-loop playbook

Use this for applications that consume data from SDRs, cameras, sensors, DAQs, storage/network devices, vendor SDKs, shared libraries, services, or other processes.

## Integration inventory

Record:
- Device/service model and firmware version.
- Transport: USB, PCIe, Ethernet, serial, shared memory, IPC, or other.
- Host OS/kernel, CPU architecture, compiler, driver, SDK/library versions.
- API style: synchronous read, callback, polling, async queue, stream, RPC.
- Data format, rate, block size, channels, timestamps and clock domain.
- Buffer ownership, alignment, lifetime, and reuse behavior.
- Thread-safety, callback thread, blocking, timeout, cancellation, and error semantics.
- Permissions, device nodes, udev rules, kernel modules, runtime library paths.

Do not infer undocumented behavior from function names alone.

## Three test modes

| Mode | Purpose | What it validates |
|---|---|---|
| Synthetic/mock | Fast deterministic tests | Application logic, edge cases, overload behavior |
| Recorded replay | Repeatable performance runs | DSP/pipeline performance on fixed data |
| Live hardware | End-to-end validation | Device, transport, driver, SDK, buffers, application |

Record the mode in every benchmark result. A replay benchmark cannot prove live hardware throughput or driver latency.

## SDR-style streaming measurements

Capture, as relevant:
- Configured and observed sample rate.
- Consumed samples/s and processed blocks/s.
- Block size and block duration.
- Capture-to-processing/output latency.
- p50/p95/p99/p99.9 and jitter.
- Dropped samples, sequence gaps, overflow/underflow, overruns.
- Queue depth/high-water mark and buffer occupancy.
- Callback duration and time waiting for data.
- Copies/allocations per block and bytes moved.
- Per-stage CPU time/cycles and total CPU utilization.

Data loss or an unbounded queue is a correctness/system-stability failure, not a performance win.

## Interface contract checklist

Before optimizing an API boundary, verify:
- ABI and binary compatibility across compiler/standard-library versions.
- Data layout, element type, endianness, alignment, units, and version fields.
- Buffer allocation/free ownership and pointer lifetime.
- Whether callbacks may run concurrently or on SDK-owned threads.
- Whether API calls are blocking, reentrant, cancellable, or thread-safe.
- Error, timeout, disconnect, overflow, and backpressure behavior.
- Timestamp semantics and clock synchronization.

For a project-controlled cross-toolchain boundary, consider an opaque-handle C ABI with versioned structs and explicit ownership. If using a vendor C++ SDK, isolate it in an adapter compiled with the supported toolchain.

## Hardware safety and reproducibility

- Identify the exact device before starting a live test.
- Default to receive-only/read-only behavior for acquisition tasks.
- Do not transmit, retune, change gain/sample rate/bandwidth, reset, or flash hardware without explicit authorization.
- Avoid multiple processes competing for an exclusive device.
- Record firmware, driver, SDK, device serial/model identifier (redact sensitive identifiers in shared reports), and capture settings.
- Use fixed recorded captures for repeatable regression tests; use live capture to validate the real end-to-end path.

## Typical pipeline instrumentation

Add counters/timestamps at boundaries, not excessive logging in the hot path:
1. Device/SDK delivers block.
2. Application accepts block.
3. Block enters processing queue.
4. Processing starts.
5. Processing completes.
6. Output is emitted.

Use monotonic clocks and understand device-vs-host clock domains. Prefer low-overhead counters or sampled tracing; measure instrumentation overhead.

## Failure and stress scenarios

Test:
- Sustained nominal input rate.
- Bursts and temporary consumer slowdown.
- Queue full and backpressure.
- Device disconnect/reconnect.
- Invalid or short blocks.
- Timeout and API error paths.
- Long-duration soak for leaks, queue growth, thermal throttling, and drift.
- Concurrent start/stop only if the API contract permits it.

Never run disruptive hardware scenarios without permission and a recovery plan.
