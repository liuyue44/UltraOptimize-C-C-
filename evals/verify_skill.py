#!/usr/bin/env python3
"""Maintainer verification watchdog for UltraOptimize (ADR-0001 budgets + CLI + fixture compilation)."""

from __future__ import annotations

import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "ultraoptimize"
UOPT = SKILL_DIR / "scripts" / "uopt.py"
PROBE_SH = SKILL_DIR / "scripts" / "probe_target.sh"
FIXTURES = ROOT / "evals" / "fixtures"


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
    # Minimal 64-bit Mach-O header + 1 LC_SEGMENT_64 (0x19) containing __text (2048 B) and __data (512 B)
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

    if b"\r" in PROBE_SH.read_bytes():
        errs.append("probe_target.sh contains CRLF (\\r); must be pure LF for embedded /bin/sh")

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
    pr = _run_uopt("probe", "--format", "json")
    if pr.returncode != 0 or json.loads(pr.stdout).get("logical_cpus", 0) < 1:
        errs.append(f"uopt.py probe failed: {pr.stderr}")

    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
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
                errs.append("Expected spawn-noise warning when p50_ms < 20 ms")

        # ELF32 + Mach-O 64 checks
        elf_path = tmp / "fw.elf"
        elf_path.write_bytes(_build_synthetic_elf32())
        edata = json.loads(_run_uopt("elf", str(elf_path), "--format", "json").stdout)
        if edata["flash_bytes"] != 1408 or edata["ram_bytes"] != 640 or "soft_double_emulation" not in edata["hazards"]:
            errs.append(f"Unexpected ELF parse output: {edata}")
        if _run_uopt("elf", str(elf_path), "--flash-limit", "1000").returncode != 1:
            errs.append("Expected exit 1 on --flash-limit breach")

        macho_path = tmp / "app.macho"
        macho_path.write_bytes(_build_synthetic_macho64())
        mdata = json.loads(_run_uopt("elf", str(macho_path), "--format", "json").stdout)
        if mdata["flash_bytes"] != 2560 or mdata["ram_bytes"] != 512:
            errs.append(f"Unexpected Mach-O 64 parse output: {mdata}")

        # ASM check including movsxd / vpgatherdd (ext_gather)
        s_path = tmp / "kern.s"
        s_path.write_text(
            "hot_fn:\n  mov rax, [rsp+0x18]\n  movsxd rcx, edx\n  vpgatherdd ymm0, [rdi+ymm1*4], ymm2\n"
            "  div rcx\n  cmovne rax, rdx\n  bl __aeabi_dmul\n  b.hs core::panicking::panic_bounds_check\n  ret\n",
            encoding="utf-8",
        )
        as_cnt = json.loads(_run_uopt("asm", str(s_path), "--symbol", "hot_fn", "--format", "json").stdout)["hot_fn"]["counts"]
        if as_cnt["ext_gather"] < 2 or as_cnt["spills"] < 1 or as_cnt["panic"] < 1:
            errs.append(f"ASM pathology counts inaccurate: {as_cnt}")

        # Real Cortex-M4F compilation check
        arm_gcc = shutil.which("arm-none-eabi-gcc")
        if arm_gcc:
            asm_out, obj_out = tmp / "mcu_fixture.s", tmp / "mcu_fixture.o"
            c_src = FIXTURES / "mcu_soft_double_and_mmio.c"
            flags = ["-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16", "-mfloat-abi=hard", "-O2"]
            subprocess.run([arm_gcc, *flags, "-S", str(c_src), "-o", str(asm_out)], check=True)
            subprocess.run([arm_gcc, *flags, "-c", str(c_src), "-o", str(obj_out)], check=True)
            bad_asm = json.loads(_run_uopt("asm", str(asm_out), "--symbol", "isr_filter_bad", "--format", "json").stdout)["isr_filter_bad"]["counts"]
            good_asm = json.loads(_run_uopt("asm", str(asm_out), "--symbol", "isr_filter_good", "--format", "json").stdout)["isr_filter_good"]["counts"]
            if bad_asm["soft_fp"] < 1 or good_asm["soft_fp"] != 0 or good_asm["insns"] >= bad_asm["insns"]:
                errs.append(f"Real Cortex-M4F fixture codegen check failed: bad={bad_asm}, good={good_asm}")

        # Epsilon Dominance + Zero-metric + Complexity Risk Margin check
        eps_file = tmp / "eps.json"
        eps_file.write_text(json.dumps([
            {"name": "SlowBase", "risk_tier": "low", "correct": True, "metrics": {"latency_p50_ms": 10.0, "flash_bytes": 50000, "allocs_per_op": 4}},
            {"name": "CleanSafe", "risk_tier": "low", "correct": True, "metrics": {"latency_p50_ms": 2.0, "flash_bytes": 50016, "allocs_per_op": 0}},
            {"name": "Risky300LocUnsafe", "risk_tier": "high", "correct": True, "metrics": {"latency_p50_ms": 1.93, "flash_bytes": 50200, "allocs_per_op": 0}},
        ]), encoding="utf-8")
        eps_res = {
            c["name"]: c for c in json.loads(
                _run_uopt("pareto", str(eps_file), "--epsilon", "0.015", "--risk-margin", "0.10", "--primary", "latency_p50_ms", "--format", "json").stdout
            )
        }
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
    arm_tag = " + Cortex-M4F compile OK" if shutil.which("arm-none-eabi-gcc") else ""
    print(f"ALL CHECKS PASSED{arm_tag} | SKILL.md={skill_kb:.2f}KB (<=5KB) | uopt.py={uopt_kb:.2f}KB (<=22KB) | bundle={total_kb:.1f}KB (<=95KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
