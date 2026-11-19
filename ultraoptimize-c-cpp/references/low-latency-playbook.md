# Low-latency playbook

Use when individual response time, responsiveness, tail latency, or jitter matters.

- Measure the true end-to-end boundary, not only a convenient inner function.
- Separate queueing, scheduling/wakeup, lock wait, allocation, I/O, and service time where possible.
- Capture p50/p95/p99/p99.9 when sample volume supports meaningful estimates; include jitter and deadline misses.
- Use realistic open-loop arrival patterns for queueing-sensitive services; avoid coordinated omission.
- Investigate lock convoying, allocator contention, context switches, cache-line bouncing, deep queues, oversubscription, and batching delay.
- Bounded queues and backpressure can prevent queue explosion; verify their effect on throughput and tail latency.
- Avoid assuming lock-free is automatically faster; measure retries, cache-line traffic, and starvation.
- Do not claim hard real-time guarantees from percentile benchmarks. Worst-case execution-time analysis requires explicit platform and scheduling assumptions.
