# Throughput playbook

Use for batch, bulk, streaming, or sustained-work workloads.

- Measure sustained useful work/s, requests/s, samples/s, or bytes/s.
- Include realistic input distributions, batch sizes, concurrency, and steady-state duration.
- Identify saturation: compute, memory bandwidth, storage/network, locks, or downstream consumers.
- Consider vectorization, batching, pipelining, work partitioning, NUMA placement, and amortized setup costs when evidence supports them.
- Measure latency as well when consumers wait for individual outputs.
- Report single-thread baseline and scaling across useful core counts; explain diminishing returns.
- Do not increase throughput by violating memory, correctness, fairness, energy, or latency constraints.
