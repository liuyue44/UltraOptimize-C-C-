# Benchmark protocol

A benchmark must represent the real workload and distinguish improvements from noise.

## Reproducibility checklist
1. Same machine, CPU/power mode, OS, compiler, flags, build type, inputs, and concurrency for before/after.
2. Production-like optimized build.
3. Warm-up and cold-start measured separately when both matter.
4. Multiple independent repetitions; report median and spread (IQR, standard deviation, or confidence interval).
5. Record hardware, OS/kernel, compiler, flags, input shape, thread count, command, and environmental conditions.
6. Avoid concurrent benchmark processes; note thermal throttling, frequency changes, virtualization, and background load.
7. Consume and validate outputs to prevent dead-code elimination.
8. Include representative small/medium/large inputs and distributions.
9. Save raw results and exact commands.
10. For services, use realistic arrival patterns and avoid coordinated omission.

## Metrics
- Latency: p50/p95/p99/p99.9 when sample volume supports stable estimates; include jitter and deadline misses where relevant.
- Throughput: sustained ops/s, requests/s, samples/s, or bytes/s.
- CPU: cycles/op, instructions/op, IPC as diagnostic, context switches, migrations.
- Memory: peak RSS, allocation count/bytes, bandwidth, cache/TLB evidence.
- Energy: joules/op only with suitable measurement.

Never treat throughput as a proxy for latency or vice versa. Separate queueing delay and service time when possible. Report both if both are objectives.

## Linux examples
```bash
perf stat -r 10 -e cycles,instructions,branches,branch-misses,cache-references,cache-misses ./benchmark
perf record -g -- ./program representative_arguments
perf report
objdump -dC ./binary | less
llvm-objdump -d --demangle ./binary
```
Counters and permissions vary; check `perf list`. Do not compare raw hardware counters across unlike CPU models as if directly equivalent.

## Statistical caution
- Use enough samples for tail percentiles; p99.9 from a tiny sample is meaningless.
- Report distributions and run-to-run variability, not only the best run.
- Consider randomized/alternating candidate order.
- A gain smaller than noise is inconclusive, not a win.
- Use open-loop load testing for queueing-sensitive systems; closed-loop tests can hide overload and coordinated omission.


## Hardware-connected and pipeline benchmarks

For device/SDK pipelines, record whether the run uses synthetic input, recorded replay, or live hardware. These modes answer different questions.

- Synthetic/mock: deterministic correctness, edge cases, overload and queue tests.
- Recorded replay: repeatable algorithm and pipeline comparisons.
- Live hardware: end-to-end validation including transport, driver, SDK, buffering, and scheduling.

Measure stage timestamps and queue depth where possible. For streaming workloads, record input rate, consumed rate, dropped samples, overruns/underruns, buffer occupancy, and end-to-end latency. A faster processing kernel is not a system improvement if the application loses data or accumulates backlog.

Use monotonic clocks. If device timestamps and host timestamps use different clock domains, do not subtract them without a valid synchronization/conversion method. Keep instrumentation low-overhead and measure its cost.
