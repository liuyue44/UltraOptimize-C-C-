# Objective profile template

Fill this before invasive optimization. Multiple objectives are allowed.

```text
Workload / product boundary:
Representative inputs and distributions:
Deployment hardware / OS / compiler:
Interface / device / SDK:
Transport and process boundaries:
Data format / rate / block size / ownership:
Test mode (mock / replay / live hardware):

Objectives (rank only if justified):
- Latency / tail latency / jitter:
- Throughput:
- Scalability:
- Memory / allocation / bandwidth:
- CPU / energy:
- Startup / code size:
- Real-time deadlines:

Hard constraints / SLOs:
Soft preferences:
Allowed trade-offs:
Correctness / numeric tolerance / determinism:
Supported platforms and portability:
Benchmark and profiling plan:
Unknowns and assumptions:
```

Examples of multi-objective acceptance gates:
- p99 <= 5 ms AND >= 20k requests/s AND RSS <= 1 GiB.
- >= 100 GB/s throughput AND numerical error <= 1e-6.
- deadline miss rate = 0 in the tested envelope AND RAM <= 256 KiB.
Do not invent thresholds; obtain them from the user or mark them as provisional assumptions.
