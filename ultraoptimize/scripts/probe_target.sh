#!/bin/sh
# Universal POSIX /bin/sh target hardware & benchmark-hazard probe.
# Zero dependencies beyond standard POSIX / BusyBox utilities.
# Usage:
#   sh probe_target.sh              # Markdown summary
#   sh probe_target.sh --json       # JSON output
#   ssh user@board "tr -d '\r' | sh -s -- --json" < probe_target.sh

set -eu

FORMAT="markdown"
if [ "${1:-}" = "--json" ]; then
    FORMAT="json"
fi

json_escape() {
    printf '%s' "$1" | tr '\000\r\n\t' '    ' | sed 's/\\/\\\\/g; s/"/\\"/g'
}

read_first_line() {
    if [ -r "$1" ]; then
        tr -d '\000\r' < "$1" 2>/dev/null | head -n 1 || true
    fi
}

HOSTNAME_VAL="$(uname -n 2>/dev/null || echo unknown)"
OS_KERNEL="$(uname -sr 2>/dev/null || echo unknown)"
ARCH="$(uname -m 2>/dev/null || echo unknown)"

BOARD_MODEL=""
if [ -r /proc/device-tree/model ]; then
    BOARD_MODEL="$(read_first_line /proc/device-tree/model)"
elif [ -r /sys/devices/virtual/dmi/id/product_name ]; then
    BOARD_MODEL="$(read_first_line /sys/devices/virtual/dmi/id/product_name)"
fi
[ -z "$BOARD_MODEL" ] && BOARD_MODEL="generic-$ARCH"

DT_COMPAT=""
if [ -r /proc/device-tree/compatible ]; then
    DT_COMPAT="$(tr '\000' ' ' < /proc/device-tree/compatible 2>/dev/null | sed 's/ *$//' || true)"
fi

CPU_CORES="$(getconf _NPROCESSORS_ONLN 2>/dev/null || grep -c '^processor' /proc/cpuinfo 2>/dev/null || echo 1)"
CPU_MODEL=""
ISA_FLAGS=""
if [ -r /proc/cpuinfo ]; then
    CPU_MODEL="$(grep -m1 -E '^(model name|Model|Processor|cpu model|uarch)' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^ *//' || true)"
    ISA_FLAGS="$(grep -m1 -E '^(Features|flags|isa)' /proc/cpuinfo 2>/dev/null | cut -d: -f2- | sed 's/^ *//' || true)"
fi

MEM_KB="$(grep -m1 '^MemTotal:' /proc/meminfo 2>/dev/null | awk '{print $2}' || echo 0)"
RT_PREEMPT="no"
if [ -r /sys/kernel/realtime ] && [ "$(read_first_line /sys/kernel/realtime)" = "1" ]; then
    RT_PREEMPT="yes"
elif uname -v 2>/dev/null | grep -qi 'PREEMPT_RT'; then
    RT_PREEMPT="yes"
fi
ISOLATED_CPUS="$(read_first_line /sys/devices/system/cpu/isolated)"

TOOLS=""
for t in gcc clang rustc go perf cyclictest taskset chrt renice sysctl v4l2-ctl iio_info objdump llvm-objdump; do
    if command -v "$t" >/dev/null 2>&1; then
        TOOLS="${TOOLS:+$TOOLS, }$t"
    fi
done

WARNINGS=""
add_warn() {
    if [ -z "$WARNINGS" ]; then
        WARNINGS="$1"
    else
        WARNINGS="$WARNINGS | $1"
    fi
}

POLICIES=""
FIRST_MAX=""
ASYMMETRIC="no"
for pol in /sys/devices/system/cpu/cpufreq/policy*; do
    [ -d "$pol" ] || continue
    pname="$(basename "$pol")"
    cpus="$(read_first_line "$pol/related_cpus")"
    gov="$(read_first_line "$pol/scaling_governor")"
    cur="$(read_first_line "$pol/scaling_cur_freq")"
    max="$(read_first_line "$pol/cpuinfo_max_freq")"
    entry="${pname}(cpus=${cpus},gov=${gov},cur=${cur}kHz,max=${max}kHz)"
    POLICIES="${POLICIES:+$POLICIES; }$entry"
    if [ -n "$gov" ] && [ "$gov" != "performance" ]; then
        add_warn "CPU $pname uses dynamic governor '$gov' (ramp-up jitter risk)"
    fi
    if [ -n "$max" ]; then
        if [ -z "$FIRST_MAX" ]; then
            FIRST_MAX="$max"
        elif [ "$max" != "$FIRST_MAX" ]; then
            ASYMMETRIC="yes"
        fi
    fi
done
if [ "$ASYMMETRIC" = "yes" ]; then
    if command -v taskset >/dev/null 2>&1; then
        add_warn "Asymmetric CPU clusters detected; pin benchmark/RT threads via taskset"
    else
        add_warn "Asymmetric CPU clusters detected; no taskset (pin via sched_setaffinity)"
    fi
fi

DEVFREQS=""
for df in /sys/class/devfreq/*; do
    [ -d "$df" ] || continue
    dname="$(basename "$df")"
    dgov="$(read_first_line "$df/governor")"
    dcur="$(read_first_line "$df/cur_freq")"
    DEVFREQS="${DEVFREQS:+$DEVFREQS; }${dname}(gov=${dgov},cur=${dcur})"
    case "$dgov" in
        *ondemand*|*powersave*|*podgov*)
            add_warn "devfreq '$dname' uses '$dgov' (memory/bus/GPU clock variance risk)"
            ;;
    esac
done

THERMALS=""
for tz in /sys/class/thermal/thermal_zone*; do
    [ -d "$tz" ] || continue
    ttype="$(read_first_line "$tz/type")"
    traw="$(read_first_line "$tz/temp")"
    if [ -n "$traw" ] && [ "$traw" -gt 1000 ] 2>/dev/null; then
        tc=$((traw / 1000))
        THERMALS="${THERMALS:+$THERMALS; }${ttype}=${tc}C"
        if [ "$tc" -ge 75 ]; then
            add_warn "Thermal zone '$ttype' at ${tc}C (throttling risk)"
        fi
    fi
done

USBFS_MB="$(read_first_line /sys/module/usbcore/parameters/usbfs_memory_mb)"
RMEM_MAX="$(read_first_line /proc/sys/net/core/rmem_max)"
WMEM_MAX="$(read_first_line /proc/sys/net/core/wmem_max)"
TCP_IDLE="$(read_first_line /proc/sys/net/ipv4/tcp_slow_start_after_idle)"
IO_SYSCTLS=""
[ -n "$USBFS_MB" ] && IO_SYSCTLS="usbfs_memory_mb=${USBFS_MB}"
[ -n "$RMEM_MAX" ] && IO_SYSCTLS="${IO_SYSCTLS:+$IO_SYSCTLS, }rmem_max=${RMEM_MAX}"
[ -n "$WMEM_MAX" ] && IO_SYSCTLS="${IO_SYSCTLS:+$IO_SYSCTLS, }wmem_max=${WMEM_MAX}"
[ -n "$TCP_IDLE" ] && IO_SYSCTLS="${IO_SYSCTLS:+$IO_SYSCTLS, }tcp_slow_start_after_idle=${TCP_IDLE}"
if [ -n "$USBFS_MB" ] && [ "$USBFS_MB" -gt 0 ] 2>/dev/null && [ "$USBFS_MB" -lt 64 ] 2>/dev/null; then
    add_warn "usbcore.usbfs_memory_mb=${USBFS_MB}MB (<64MB caps high-rate USB3 SDR/camera URBs)"
fi
if [ -n "$RMEM_MAX" ] && [ "$RMEM_MAX" -lt 1048576 ] 2>/dev/null; then
    add_warn "net.core.rmem_max=${RMEM_MAX}B (<1MiB silently clamps SO_RCVBUF)"
fi
if [ -n "$WMEM_MAX" ] && [ "$WMEM_MAX" -lt 1048576 ] 2>/dev/null; then
    add_warn "net.core.wmem_max=${WMEM_MAX}B (<1MiB silently clamps SO_SNDBUF)"
fi

if command -v vcgencmd >/dev/null 2>&1; then
    THROT="$(vcgencmd get_throttled 2>/dev/null || true)"
    if [ -n "$THROT" ] && [ "$THROT" != "throttled=0x0" ]; then
        add_warn "vcgencmd reports $THROT (under-voltage or thermal throttling)"
    fi
fi

SUBSYSTEMS=""
check_glob() {
    label="$1"
    pattern="$2"
    for item in $pattern; do
        if [ -e "$item" ]; then
            SUBSYSTEMS="${SUBSYSTEMS:+$SUBSYSTEMS, }$label"
            return
        fi
    done
}
check_glob "dma_heap(DMA-BUF)" "/dev/dma_heap/*"
check_glob "v4l2(/dev/video*)" "/dev/video*"
check_glob "drm_gpu(/dev/dri/renderD*)" "/dev/dri/renderD*"
check_glob "iio(/sys/bus/iio/devices/*)" "/sys/bus/iio/devices/iio:device*"
check_glob "spidev" "/dev/spidev*"
check_glob "socketcan" "/sys/class/net/can*"
check_glob "uio" "/dev/uio*"
check_glob "fpga_mgr" "/sys/class/fpga_manager/fpga*"
check_glob "rga_2d" "/dev/rga"
check_glob "mpp_vpu" "/dev/mpp_service"
check_glob "hailo_npu" "/dev/hailo*"
check_glob "jetson_gpu" "/dev/nvgpu/igpu*/ctrl"
check_glob "jetson_nvhost" "/dev/nvhost-ctrl*"

STORAGE=""
for blk in /sys/block/*; do
    [ -d "$blk" ] || continue
    bname="$(basename "$blk")"
    case "$bname" in
        loop*|ram*|zram*) continue ;;
    esac
    STORAGE="${STORAGE:+$STORAGE, }$bname"
done

if [ "$FORMAT" = "json" ]; then
    printf '{\n'
    printf '  "hostname": "%s",\n' "$(json_escape "$HOSTNAME_VAL")"
    printf '  "os_kernel": "%s",\n' "$(json_escape "$OS_KERNEL")"
    printf '  "arch": "%s",\n' "$(json_escape "$ARCH")"
    printf '  "board_model": "%s",\n' "$(json_escape "$BOARD_MODEL")"
    printf '  "dt_compatible": "%s",\n' "$(json_escape "$DT_COMPAT")"
    printf '  "cpu_cores": %s,\n' "$CPU_CORES"
    printf '  "cpu_model": "%s",\n' "$(json_escape "$CPU_MODEL")"
    printf '  "asymmetric_clusters": "%s",\n' "$ASYMMETRIC"
    printf '  "isa_flags": "%s",\n' "$(json_escape "$ISA_FLAGS")"
    printf '  "mem_kb": %s,\n' "${MEM_KB:-0}"
    printf '  "preempt_rt": "%s",\n' "$RT_PREEMPT"
    printf '  "isolated_cpus": "%s",\n' "$(json_escape "$ISOLATED_CPUS")"
    printf '  "cpufreq": "%s",\n' "$(json_escape "$POLICIES")"
    printf '  "devfreq": "%s",\n' "$(json_escape "$DEVFREQS")"
    printf '  "thermals": "%s",\n' "$(json_escape "$THERMALS")"
    printf '  "io_sysctls": "%s",\n' "$(json_escape "$IO_SYSCTLS")"
    printf '  "hardware_subsystems": "%s",\n' "$(json_escape "$SUBSYSTEMS")"
    printf '  "block_devices": "%s",\n' "$(json_escape "$STORAGE")"
    printf '  "available_tools": "%s",\n' "$(json_escape "$TOOLS")"
    printf '  "warnings": "%s"\n' "$(json_escape "$WARNINGS")"
    printf '}\n'
else
    printf '# Target Hardware & Benchmark Pre-Flight Probe\n\n'
    printf -- '- **Host / Kernel / Arch:** `%s` | `%s` | `%s`\n' "$HOSTNAME_VAL" "$OS_KERNEL" "$ARCH"
    printf -- '- **Board / System Model:** `%s`\n' "$BOARD_MODEL"
    [ -n "$DT_COMPAT" ] && printf -- '- **Device-Tree Compatible:** `%s`\n' "$DT_COMPAT"
    printf -- '- **CPU (%s cores, asymmetric=%s):** `%s`\n' "$CPU_CORES" "$ASYMMETRIC" "${CPU_MODEL:-unknown}"
    [ -n "$ISA_FLAGS" ] && printf -- '- **ISA Features:** `%s`\n' "$ISA_FLAGS"
    printf -- '- **Memory / RT:** `%s KiB` | `PREEMPT_RT=%s` | `isolated=%s`\n' "${MEM_KB:-0}" "$RT_PREEMPT" "${ISOLATED_CPUS:-none}"
    [ -n "$POLICIES" ] && printf -- '- **CPU Frequency Policies:** `%s`\n' "$POLICIES"
    [ -n "$DEVFREQS" ] && printf -- '- **Memory / Bus devfreq:** `%s`\n' "$DEVFREQS"
    [ -n "$THERMALS" ] && printf -- '- **Thermal Zones:** `%s`\n' "$THERMALS"
    [ -n "$IO_SYSCTLS" ] && printf -- '- **I/O & Socket Sysctls:** `%s`\n' "$IO_SYSCTLS"
    [ -n "$SUBSYSTEMS" ] && printf -- '- **Detected Hardware Subsystems:** `%s`\n' "$SUBSYSTEMS"
    [ -n "$STORAGE" ] && printf -- '- **Block Storage:** `%s`\n' "$STORAGE"
    [ -n "$TOOLS" ] && printf -- '- **Detected Tools:** `%s`\n' "$TOOLS"
    if [ -n "$WARNINGS" ]; then
        printf '\n## Benchmark Hazard Warnings\n'
        OLD_IFS="$IFS"
        IFS='|'
        for w in $WARNINGS; do
            printf -- '- **WARN:** %s\n' "$w"
        done
        IFS="$OLD_IFS"
    fi
fi
