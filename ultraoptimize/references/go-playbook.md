# Go Performance Playbook

## 1. Reuse mature Go packages & stdlib fast paths first

| Domain | First-choice Go stdlib & packages |
|---|---|
| Stdlib fast paths | `bytes` / `strings` (SIMD `Index`/`IndexByte`), `strings.Builder`, `slices`, `maps`, `sync.Pool`, `unique` |
| Compression / hash | `github.com/klauspost/compress` (`zstd`, `s2`, `gzip` SIMD), `cespare/xxhash/v2`, `zeebo/blake3` |
| Numerical / DSP | `gonum.org/v1/gonum` (`mat`, `dsp/fourier`, `blas`) |
| Serialization | `github.com/bytedance/sonic`, `github.com/goccy/go-json`, `vtprotobuf` (zero-alloc protobuf) |
| Buffer pooling | `sync.Pool` (with capacity cap), `github.com/valyala/bytebufferpool` |

## 2. Benchmarking, `benchstat`, `pprof` & `trace`

1. **Statistical benchmarks:** Always include `-benchmem` and `-count=10`, then verify via `benchstat` (or feed stdout directly to `python scripts/uopt.py pareto`):
   ```bash
   go test -run=^$ -bench=BenchmarkHot -benchmem -count=10 ./pkg/... > base.txt
   benchstat base.txt cand.txt
   ```
   Assign results to a package-level sink (`var sink any`) so dead-code elimination cannot erase work.
2. **Targeted profiles:**
   - CPU & heap churn: `go test -run=^$ -bench=BenchmarkHot -cpuprofile=cpu.pprof -memprofile=mem.pprof` → `go tool pprof -top cpu.pprof` and `go tool pprof -alloc_space -top mem.pprof` (`alloc_space` drives GC cost; `inuse_space` shows live retention).
   - Lock/scheduler stalls: inspect `-mutexprofile`, `-blockprofile`, and `go tool trace` (spot GC Mark Assist hijacking request goroutines, syscall blocks, or channel ping-pong).

## 3. Escape analysis, GC pacing & BCE

Cutting **`B/op` and `allocs/op`** is usually Go's highest-leverage throughput and p99 optimization:

- **Compiler escape & BCE diagnostics:**
  ```bash
  go build -gcflags="-m=2" ./pkg/... 2>&1 | grep -E "escapes to heap|moved to heap"
  go build -gcflags="-d=ssa/check_bce/debug=1" ./pkg/...
  ```
- **Eliminate heap escapes:**
  - Avoid interface boxing (`any`, `fmt.Sprintf`, variadic loggers) on hot paths; append into pre-sized `[]byte` via `strconv.AppendInt`/`AppendFloat`.
  - Return small short-lived structs by value; use stack-backed arrays (`var buf [128]byte; b := buf[:0]`) when typical payloads fit.
  - Pre-size containers (`make([]T, 0, n)`, `make(map[K]V, n)`) and reuse maps via `clear(m)`.
  - **`sync.Pool` safety:** Always `Reset()` before `Put()`, and drop oversized buffers (`if cap(b) > 64<<10 { return }`) so rare spikes do not pin memory per P.
- **Bounds Check Elimination (BCE):** Guard slice length before loops (`if len(dst) < len(src) { return }`) or hoist the highest fixed index (`_ = b[7]` / `binary.LittleEndian.Uint64(b)`).
- **GC ceiling:** Set `GOMEMLIMIT` (~85% of container limit) alongside `GOGC` to prevent OOMs without CPU thrashing.

## 4. Concurrency, `default.pgo` & `cgo` crossing rules

- Bound goroutine fan-out with worker pools/semaphores; batch slices (`[]Item`) across channels instead of per-item sends; prefer sharded `sync.RWMutex` maps over `sync.Map` on write-heavy workloads (`sync.Map` shines only on disjoint/read-mostly keys); enforce `go test -race ./...` as a `Hard Gate`.
- **PGO:** Place a production 30s CPU profile at `default.pgo` in `main` (`go build` auto-applies hot inlining and interface devirtualization for 2–14% typical gains).
- **`cgo` hazard:** Each `cgo` call costs ~40–100+ ns of scheduler/stack transition and blocks Go escape/inline optimization across the call. **Never call `cgo` per element inside tight loops**—cross `cgo` only on coarse contiguous buffers where native SIMD savings dwarf transition cost.
