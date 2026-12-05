# UltraOptimize Skill

Measurement-driven performance engineering skill for **C, C++, Rust, and Go** across servers, desktops, **universal Embedded Linux boards/SoCs**, and **bare-metal/RTOS microcontrollers or DSPs**.

Compatible with **Antigravity**, **Codex**, **Claude Code**, and any agent supporting the open `SKILL.md` + `references/` + `scripts/` specification.

## Install

```bash
mkdir -p /path/to/your-project/.agents/skills
cp -r ultraoptimize /path/to/your-project/.agents/skills/
```

## Bundled zero-dependency tools (`scripts/`)

- `python scripts/uopt.py <probe|bench|elf|asm|pareto>` — Cross-platform host/board probe, ABBA statistical runner, native ELF/PE footprint + MCU hazard scanner, C/C++/Rust assembly pathology counter, and multi-format `Pareto Optimal` evaluator (ingests Google Benchmark JSON, Criterion `estimates.json`, `go test -bench`, and `uopt.py bench` JSON).
- `sh scripts/probe_target.sh [--json]` — Pure POSIX `/bin/sh` hardware & governor/thermal probe for Python-less BusyBox/Buildroot/Yocto Linux targets.
