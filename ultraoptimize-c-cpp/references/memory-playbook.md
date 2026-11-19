# Memory and data-movement playbook

Use when memory footprint, cache behavior, allocation, bandwidth, or data movement is material.

- Measure peak RSS/working set, allocation count/bytes, bandwidth, cache/TLB behavior, and page faults as relevant.
- Distinguish cache-resident microbenchmarks from production working sets.
- Look for pointer chasing, poor locality, oversized structures, unnecessary copies/conversions, allocator contention, and false sharing.
- Consider AoS vs SoA, compact representations, arenas/pools, object reuse, alignment, and NUMA placement only when workload evidence supports them.
- Prefetching is not automatically beneficial; it can waste bandwidth or evict useful lines.
- Do not reduce memory use in ways that increase latency or CPU cost beyond the objective constraints.
- Keep ownership, lifetime, alignment, and concurrency correctness intact.
