# UltraOptimize Skill

Measurement-driven performance engineering skill for **C, C++, Rust, and Go** across servers, desktops, **universal Embedded Linux boards/SoCs**, and **bare-metal/RTOS microcontrollers or DSPs**.

Compatible with **Antigravity**, **Codex**, **Claude Code**, and any agent supporting the open `SKILL.md` + `references/` + `scripts/` specification.

## Install

```bash
mkdir -p /path/to/your-project/.agents/skills
cp -r ultraoptimize /path/to/your-project/.agents/skills/
```

## Bundled zero-dependency tools (`scripts/`)

- `python scripts/uopt.py <probe|bench|elf|asm|pareto>` — Cross-platform host/board probe, ABBA statistical runner (with `--pre-baseline`/`--pre-candidate` hooks & `--metric-regex`), native ELF/PE/Mach-O footprint + MCU hazard scanner, cross-arch (`e_machine` + `nm -S` slice) C/C++/Rust assembly pathology counter, and multi-format `Pareto Optimal` evaluator (all supporting `--format {markdown,json}` and `--out`).
- `sh scripts/probe_target.sh [--json]` — Pure POSIX `/bin/sh` hardware, governor, thermal, and socket/USB buffer probe for Python-less BusyBox/Buildroot/Yocto Linux targets (`ssh user@board "tr -d '\r' | sh -s -- --json" < scripts/probe_target.sh`).
