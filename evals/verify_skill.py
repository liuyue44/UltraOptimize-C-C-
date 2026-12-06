#!/usr/bin/env python3
"""Maintainer verification watchdog for UltraOptimize (ADR-0001 budgets + CLI + fixture compilation)."""

from __future__ import annotations

import importlib.util
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "ultraoptimize"
UOPT = SKILL_DIR / "scripts" / "uopt.py"
PROBE_SH = SKILL_DIR / "scripts" / "probe_target.sh"
FIXTURES = ROOT / "evals" / "fixtures"


def _load_uopt_module():
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec = importlib.util.spec_from_file_location("uopt", UOPT)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def _run_uopt(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(UOPT), *args],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", check=False,
    )


def _build_synthetic_elf32(extra_symbol: bytes = b"__aeabi_dmul") -> bytes:
    shstr = b"\x00.shstrtab\x00.text\x00.rodata\x00.data\x00.bss\x00"
    shstr_padded = shstr + (b"\x00" * ((4 - len(shstr) % 4) % 4))
    payload = b"\x00" * 64 + extra_symbol + b"\x00"
    shstr_off = 52 + len(payload)
    shoff = shstr_off + len(shstr_padded)

    def shdr(name_off: int, sh_type: int, off: int, size: int) -> bytes:
        return struct.pack("<10I", name_off, sh_type, 0, 0, off, size, 0, 0, 4, 0)

    hdr = struct.pack(
        "<4sBBBB8xHHIIIIIHHHHHH",
        b"\x7fELF", 1, 1, 1, 0, 2, 40, 1, 0, 0, shoff, 0, 52, 0, 0, 40, 6, 1,
    )
    secs = b"".join([
        shdr(0, 0, 0, 0),
        shdr(1, 3, shstr_off, len(shstr)),
        shdr(11, 1, 52, 1024),
        shdr(17, 1, 52, 256),
        shdr(25, 1, 52, 128),
        shdr(31, 8, 52, 512),
    ])
    return hdr + payload + shstr_padded + secs


def _build_synthetic_macho64() -> bytes:
    sec_text = struct.pack("<16s16sQQIIIIIIII", b"__text", b"__TEXT", 0, 2048, 0, 0, 0, 0, 0, 0, 0, 0)
    sec_data = struct.pack("<16s16sQQIIIIIIII", b"__data", b"__DATA", 0, 512, 0, 0, 0, 0, 0, 0, 0, 0)
    cmd_size = 72 + len(sec_text) + len(sec_data)
    seg = struct.pack("<II16sQQQQiiII", 0x19, cmd_size, b"__TEXT", 0, 2560, 0, 2560, 7, 5, 2, 0)
    hdr = struct.pack("<IIIIIIII", 0xFEEDFACF, 0x01000007, 3, 2, 1, cmd_size, 0, 0)
    return hdr + seg + sec_text + sec_data


def check_budgets_and_links() -> list[str]:
    errs: list[str] = []
    skill_md = SKILL_DIR / "SKILL.md"
    if skill_md.stat().st_size > 5120:
        errs.append(f"SKILL.md size {skill_md.stat().st_size} B exceeds 5120 B (5 KB) cap")
    if UOPT.stat().st_size > 22528:
        errs.append(f"uopt.py size {UOPT.stat().st_size} B exceeds 22528 B (22 KB) cap")

    refs = sorted((SKILL_DIR / "references").glob("*.md"))
    if len(refs) != 8:
        errs.append(f"Expected 8 reference files, found {len(refs)}")
    top3 = sum(sorted((f.stat().st_size for f in refs), reverse=True)[:3])
    if top3 > 18432:
        errs.append(f"Largest 3 references sum to {top3} B, exceeding 18432 B (18 KB) Active Context Budget")

    scripts = [f.name for f in (SKILL_DIR / "scripts").iterdir() if f.is_file()]
    if sorted(scripts) != ["probe_target.sh", "uopt.py"]:
        errs.append(f"Expected scripts=['probe_target.sh', 'uopt.py'], got {sorted(scripts)}")

    total = sum(f.stat().st_size for f in SKILL_DIR.rglob("*") if f.is_file())
    if total > 97280:
        errs.append(f"Total ultraoptimize/ bundle size {total} B exceeds 97280 B (95 KB) cap")

    for f in SKILL_DIR.rglob("*"):
        if f.is_file() and b"\r" in f.read_bytes():
            errs.append(f"{f.relative_to(ROOT)} contains CRLF (\\r); must be pure LF")

    link_re = re.compile(r"\]\((?!https?://|#|conversation://|file://)([^)]+)\)")
    for md in ROOT.rglob("*.md"):
        text = md.read_text(encoding="utf-8")
        for m in link_re.finditer(text):
            rel = m.group(1).split("#", 1)[0]
            if rel and not (md.parent / rel).exists():
                errs.append(f"Broken link in {md.relative_to(ROOT)}: {rel}")

    glossary = (ROOT / "GLOSSARY.md").read_text(encoding="utf-8")
    avoid_terms: list[str] = []
    for ln in glossary.splitlines():
        if ln.startswith("_Avoid_:"):
            avoid_terms.extend(t.strip().lower() for t in ln.split(":", 1)[1].split(",") if t.strip())
    for md in SKILL_DIR.rglob("*.md"):
        low = md.read_text(encoding="utf-8").lower()
        for bad in avoid_terms:
            if re.search(r"\b" + re.escape(bad) + r"\b", low):
                errs.append(f"Glossary avoided term '{bad}' found in {md.relative_to(ROOT)}")

    expected_fixtures = {
        "mcu_soft_double_and_mmio.c",
        "cpp_aos_aliasing_envelope.cpp",
        "rust_safe_bce_chunks.rs",
        "go_escape_and_batch.go",
    }
    actual_fixtures = {f.name for f in FIXTURES.glob("*") if f.is_file()}
    if not expected_fixtures.issubset(actual_fixtures):
        errs.append(f"Missing fixtures: {expected_fixtures - actual_fixtures}")
    return errs


def check_cli_and_fixtures() -> list[str]:
    errs: list[str] = []
    uopt_mod = _load_uopt_module()

    # Regression 1: Tegra234 / Linux -EAGAIN sysfs read returning None + full mocked Linux cmd_probe (iio:device* colon split)
    with mock.patch.object(Path, "read_bytes", return_value=None):
        if uopt_mod._r1("/sys/class/thermal/thermal_zone7/temp") != "":
            errs.append("_r1 failed to return '' when Path.read_bytes() returns None (-EAGAIN)")
    with mock.patch.object(Path, "read_bytes", side_effect=BlockingIOError(11, "Resource temporarily unavailable")):
        if uopt_mod._r1("/sys/class/thermal/thermal_zone7/temp") != "":
            errs.append("_r1 failed on BlockingIOError")
    with tempfile.TemporaryDirectory() as ltd:
        lp_out = Path(ltd) / "linux_probe.json"
        fake_sys = {
            "/proc/device-tree/model": "NVIDIA Jetson AGX Orin",
            "/sys/module/usbcore/parameters/usbfs_memory_mb": "16",
            "/proc/sys/net/core/rmem_max": "180224",
            "/sys/class/devfreq/17000000.ga10b/governor": "nvhost_podgov",
            "/sys/class/devfreq/154c0000.nvjpg/governor": "userspace",
        }
        with (
            mock.patch.object(uopt_mod.platform, "system", return_value="Linux"),
            mock.patch.object(uopt_mod, "_tx", return_value="Processor : AArch64\nFeatures : fp asimd\n"),
            mock.patch.object(uopt_mod, "_r1", side_effect=lambda p: fake_sys.get(str(p).replace("\\", "/"), "")),
            mock.patch.object(
                uopt_mod, "gg",
                side_effect=lambda pat: (
                    ["/sys/class/devfreq/17000000.ga10b", "/sys/class/devfreq/154c0000.nvjpg"]
                    if "devfreq" in pat else (["/sys/bus/iio/devices/iio:device0"] if "iio:device" in pat else [])
                ),
            ),
        ):
            ns = mock.MagicMock(format="json", out=str(lp_out))
            uopt_mod.cmd_probe(ns)
            lpd = json.loads(lp_out.read_text(encoding="utf-8"))
            if "iio" not in lpd.get("hardware_subsystems", []) or any("nvjpg" in w for w in lpd["warnings"]) or not any("ga10b" in w for w in lpd["warnings"]):
                errs.append(f"Mocked Linux cmd_probe check failed: {lpd}")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        pr_out = tmp / "probe.json"
        pr = _run_uopt("probe", "--format", "json", "--out", str(pr_out))
        if pr.returncode != 0 or json.loads(pr_out.read_text(encoding="utf-8")).get("logical_cpus", 0) < 1:
            errs.append(f"uopt.py probe --out failed: {pr.stderr}")

        if _run_uopt("bench", "--baseline-cmd", "echo ok", "--check-cmd", f'"{sys.executable}" -c "import sys; sys.exit(1)"').returncode != 2:
            errs.append("Expected exit 2 on failed --check-cmd")

        bn_json = tmp / "bench.json"
        bn = _run_uopt("bench", "--baseline-cmd", "echo fast", "--warmup", "0", "--runs", "2", "--elements", "10000", "--bytes-moved", "80000", "--json-out", str(bn_json))
        if bn.returncode != 0:
            errs.append(f"uopt.py bench failed: {bn.stderr}")
        else:
            bdata = json.loads(bn_json.read_text(encoding="utf-8"))
            st = bdata["baseline"]["stats"]
            if "ns_per_elem" not in st or "gb_per_s" not in st:
                errs.append(f"Missing SoL ns_per_elem/gb_per_s in bench stats: {st}")
            if st["p50_ms"] < 20.0 and not bdata["warnings"]:
                errs.append("Expected spawn-noise warning when p50_ms < 20 ms without --metric-regex")

        # Regression 6 + R2.2: --pre-* hooks + named --metric-regex + --metric -> direct uopt.py pareto --gate passthrough
        state_f = tmp / "daemon_state.txt"
        pre_b = f'"{sys.executable}" -c "from pathlib import Path; Path(r\'{state_f}\').write_text(\'12.5 0\')"'
        pre_c = f'"{sys.executable}" -c "from pathlib import Path; Path(r\'{state_f}\').write_text(\'4.0 0\')"'
        run_d = f'"{sys.executable}" -c "from pathlib import Path; t,d=Path(r\'{state_f}\').read_text().split(); print(f\'elapsed_ms={{t}} drops={{d}}\')"'
        mr_out = tmp / "bench_mr.json"
        mr = _run_uopt(
            "bench", "--baseline-cmd", run_d, "--candidate-cmd", run_d,
            "--pre-baseline", pre_b, "--pre-candidate", pre_c,
            "--metric-regex", r"elapsed_ms=([0-9.]+) drops=(?P<dropped_samples>\d+)",
            "--metric", "b:flash_bytes=44332", "--metric", "c:flash_bytes=40944",
            "--bytes-moved", "80000", "--warmup", "1", "--runs", "4", "--format", "json", "--out", str(mr_out),
        )
        if mr.returncode != 0:
            errs.append(f"bench --metric-regex/--pre-* failed: {mr.stderr}")
        else:
            mrd = json.loads(mr_out.read_text(encoding="utf-8"))
            if mrd["timing_source"] != "metric_regex" or mrd["comparison"]["verdict"] != "WIN" or mrd["warnings"]:
                errs.append(f"Unexpected --metric-regex bench output: {mrd}")
            if mrd["baseline"]["stats"]["p50_ms"] != 12.5 or mrd["candidate"]["stats"]["p50_ms"] != 4.0:
                errs.append(f"Pre-hook state switch mismatch: {mrd}")
            bp_res = {
                c["name"]: c for c in json.loads(
                    _run_uopt("pareto", str(mr_out), "--gate", "dropped_samples==0", "--primary", "latency_p50_ms", "--format", "json").stdout
                )
            }
            cand_m = bp_res["Cand"]["metrics"]
            if not bp_res["Cand"]["primary_best"] or "gb_per_s" not in cand_m or cand_m.get("flash_bytes") != 40944.0:
                errs.append(f"bench -> pareto passthrough failed: {bp_res}")

        # ELF32 + Mach-O 64 + --out checks
        elf_path = tmp / "fw.elf"
        elf_bytes = _build_synthetic_elf32()
        elf_path.write_bytes(elf_bytes)
        if uopt_mod._elf_hdr(elf_bytes) != (2, 40):
            errs.append(f"Expected (ET_EXEC=2, EM_ARM=40), got {uopt_mod._elf_hdr(elf_bytes)}")
        elf_out = tmp / "elf.json"
        _run_uopt("elf", str(elf_path), "--format", "json", "--out", str(elf_out))
        edata = json.loads(elf_out.read_text(encoding="utf-8"))
        if edata["flash_bytes"] != 1408 or edata["ram_bytes"] != 640 or "soft_double_emulation" not in edata["hazards"]:
            errs.append(f"Unexpected ELF parse output: {edata}")
        if _run_uopt("elf", str(elf_path), "--flash-limit", "1000").returncode != 1:
            errs.append("Expected exit 1 on --flash-limit breach")

        macho_path = tmp / "app.macho"
        macho_path.write_bytes(_build_synthetic_macho64())
        mdata = json.loads(_run_uopt("elf", str(macho_path), "--format", "json").stdout)
        if mdata["flash_bytes"] != 2560 or mdata["ram_bytes"] != 512:
            errs.append(f"Unexpected Mach-O 64 parse output: {mdata}")

        # Regression 2 & 3: GNU objdump raw hex bytes + prologue/epilogue SPILL filter + ARMv7 NEON + Thumb-2 + x86 ext_gather
        lst_path = tmp / "raw_objdump.lst"
        lst_path.write_text(
            "000104d0 <scan_neon_and_x86>:\n"
            "   104d0:\ta8c37bfd \tstp\tx29, x30, [sp, #-48]!\n"
            "   104d4:\tf9400fe0 \tldr\tx0, [sp, #24]\n"
            "   104d8:\t48 63 c9             \tmovsxd rcx, ecx\n"
            "   104dc:\tc4 e2 6d 90 04 8f    \tvpgatherdd ymm0, [rdi+ymm1*4], ymm2\n"
            "   104e2:\tf2c0 0000 \tvld2.16\t{d16-d19}, [r0]!\n"
            "   104e6:\tf2a0 0c40 \tvmull.s16\tq0, d16, d16\n"
            "   104ea:\tf3b4 8680 \tvpadal.u32\tq8, q0\n"
            "   104ee:\td104      \tbne.n\t104fa <scan_neon_and_x86+0x2a>\n"
            "   104f0:\tf002 fb79 \tbl\t12be2 <__aeabi_dmul>\n"
            "   104f4:\tfbb0 f0f1 \tudiv.w\tr0, r0, r1\n"
            "   104f8:\t54000042 \tb.hs\tcore::panicking::panic_bounds_check\n"
            "   104fc:\ta8c37bfd \tldp\tx29, x30, [sp], #48\n"
            "   10500:\td65f03c0 \tret\n",
            encoding="utf-8",
        )
        asm_out_json = tmp / "asm.json"
        _run_uopt("asm", str(lst_path), "--symbol", "scan_neon", "--format", "json", "--out", str(asm_out_json))
        as_cnt = json.loads(asm_out_json.read_text(encoding="utf-8"))["scan_neon_and_x86"]["counts"]
        if (
            as_cnt["spills"] != 1
            or as_cnt["ext_gather"] < 2
            or as_cnt["simd"] < 4
            or as_cnt["branches"] < 2
            or as_cnt["calls"] < 1
            or as_cnt["div"] < 1
            or as_cnt["soft_fp"] < 1
            or as_cnt["panic"] < 1
        ):
            errs.append(f"Raw objdump / ARMv7 NEON / Thumb-2 ASM counts inaccurate: {as_cnt}")

        # Real Cortex-M4F compilation + Regression 4 & R2.3 (linked ET_EXEC ELF slice + stripped ELF fast diagnosis)
        arm_gcc = shutil.which("arm-none-eabi-gcc")
        if arm_gcc:
            asm_out, exec_out, strip_out = tmp / "mcu_fixture.s", tmp / "mcu_fixture.elf", tmp / "mcu_stripped.elf"
            c_src = FIXTURES / "mcu_soft_double_and_mmio.c"
            flags = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2"]
            subprocess.run([arm_gcc, *flags, "-S", str(c_src), "-o", str(asm_out)], check=True)
            subprocess.run([arm_gcc, *flags, "-nostdlib", "-Wl,-e,isr_filter_good", str(c_src), "-lgcc", "-o", str(exec_out)], check=True)
            subprocess.run([arm_gcc, *flags, "-nostdlib", "-Wl,-s,-e,isr_filter_good", str(c_src), "-lgcc", "-o", str(strip_out)], check=True)
            bad_asm = json.loads(_run_uopt("asm", str(asm_out), "--symbol", "isr_filter_bad", "--format", "json").stdout)["isr_filter_bad"]["counts"]
            good_elf_asm = json.loads(_run_uopt("asm", str(exec_out), "--symbol", "isr_filter_good", "--format", "json").stdout)["isr_filter_good"]["counts"]
            if bad_asm["soft_fp"] < 1 or good_elf_asm["soft_fp"] != 0 or good_elf_asm["simd"] != 0 or good_elf_asm["insns"] >= bad_asm["insns"]:
                errs.append(f"Cortex-M4F codegen / ELF slice check failed: bad={bad_asm}, good_elf={good_elf_asm}")
            st_res = _run_uopt("asm", str(strip_out), "--symbol", "isr_filter_good")
            if st_res.returncode != 4 or "Stripped binary" not in st_res.stderr:
                errs.append(f"Expected fast stripped-binary message on -Wl,-s ELF, got rc={st_res.returncode}, stderr={st_res.stderr!r}")

        # Regression 5: probe_target.sh via WSL /bin/sh when available
        if shutil.which("wsl"):
            wsl_p = "/mnt/" + PROBE_SH.drive[0].lower() + PROBE_SH.as_posix()[2:]
            sh_res = subprocess.run(["wsl", "-e", "sh", wsl_p, "--json"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", check=False)
            if sh_res.returncode == 0:
                sh_json = json.loads(sh_res.stdout)
                if "io_sysctls" not in sh_json:
                    errs.append(f"probe_target.sh missing io_sysctls field: {sh_json}")

        # Epsilon Dominance + Zero-metric + Complexity Risk Margin + --out check
        eps_file, par_out = tmp / "eps.json", tmp / "pareto.json"
        eps_file.write_text(json.dumps([
            {"name": "SlowBase", "risk_tier": "low", "correct": True, "metrics": {"latency_p50_ms": 10.0, "flash_bytes": 50000, "allocs_per_op": 4}},
            {"name": "CleanSafe", "risk_tier": "low", "correct": True, "metrics": {"latency_p50_ms": 2.0, "flash_bytes": 50016, "allocs_per_op": 0}},
            {"name": "Risky300LocUnsafe", "risk_tier": "high", "correct": True, "metrics": {"latency_p50_ms": 1.93, "flash_bytes": 50200, "allocs_per_op": 0}},
        ]), encoding="utf-8")
        _run_uopt("pareto", str(eps_file), "--epsilon", "0.015", "--risk-margin", "0.10", "--primary", "latency_p50_ms", "--format", "json", "--out", str(par_out))
        eps_res = {c["name"]: c for c in json.loads(par_out.read_text(encoding="utf-8"))}
        if eps_res["SlowBase"]["status"] != "DOMINATED":
            errs.append(f"Expected SlowBase DOMINATED: {eps_res}")
        if not eps_res["Risky300LocUnsafe"]["high_risk_marginal"] or not eps_res["CleanSafe"]["primary_best"]:
            errs.append(f"Expected Risky300LocUnsafe flagged high_risk_marginal and CleanSafe chosen primary_best: {eps_res}")

    scen = json.loads((ROOT / "evals" / "scenarios.json").read_text(encoding="utf-8"))
    if len(scen) < 9 or not any(not s["should_trigger"] for s in scen):
        errs.append("scenarios.json must contain >=9 scenarios")
    return errs


def main() -> int:
    errors = check_budgets_and_links() + check_cli_and_fixtures()
    total_kb = sum(f.stat().st_size for f in SKILL_DIR.rglob("*") if f.is_file()) / 1024.0
    skill_kb = (SKILL_DIR / "SKILL.md").stat().st_size / 1024.0
    uopt_kb = UOPT.stat().st_size / 1024.0
    if errors:
        sys.stderr.write("VERIFY FAILED:\n" + "\n".join(f"  - {e}" for e in errors) + "\n")
        return 1
    arm_tag = " + Cortex-M4F ELF slice OK" if shutil.which("arm-none-eabi-gcc") else ""
    print(f"ALL CHECKS PASSED{arm_tag} | SKILL.md={skill_kb:.2f}KB (<=5KB) | uopt.py={uopt_kb:.2f}KB (<=22KB) | bundle={total_kb:.1f}KB (<=95KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
