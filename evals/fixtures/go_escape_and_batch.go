// Fixture 4: Go hot-path heap escape elimination (stack scratch vs fmt.Sprintf) & batching.
package fixtures

import (
	"fmt"
	"strconv"
)

func FormatMetricNaive(id int, val int64) []byte {
	// Escapes id, val (interface{} boxing) and allocates string + []byte on heap
	return []byte(fmt.Sprintf("m:%d=%d\n", id, val))
}

func AppendMetricZeroAlloc(dst []byte, id int, val int64) []byte {
	// Zero heap allocations when caller reuses dst (or passes stack [128]byte[:0])
	dst = append(dst, "m:"...)
	dst = strconv.AppendInt(dst, int64(id), 10)
	dst = append(dst, '=')
	dst = strconv.AppendInt(dst, val, 10)
	return append(dst, '\n')
}
