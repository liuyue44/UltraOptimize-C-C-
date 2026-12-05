# UltraOptimize

`ultraoptimize` 是面向 **C、C++、Rust 与 Go** 的轻量、通用系统与硬件性能工程 Skill，兼容 **Antigravity**、**Codex**、**Claude Code** 等支持开放 `SKILL.md` 规范的 AI 编程代理。

核心理念为**“锁死求证纪律与安全红线，放开情境优化方向”**（实测证据优先于任何预设套路），覆盖服务器/桌面 CPU、**任意架构与厂商的嵌入式 Linux 开发板/核心板**及**裸机与 RTOS 单片机 / DSP**。全目录严格受 [ADR-0001](docs/adr/0001-dual-runtime-single-file-cli-and-context-budgets.md) 双重体积预算保护（`SKILL.md <= 5 KB`、单次加载参考剧本 `<= 3 份 / <= 18 KB`、整个可分发目录 `<= 95 KB`），领域词汇见 [GLOSSARY.md](GLOSSARY.md)。

## 交付结构

- **主入口**：[SKILL.md](ultraoptimize/SKILL.md) 与 [英文安装说明](ultraoptimize/README.md)
- **零依赖双运行时工具（`ultraoptimize/scripts/`）**
  - [uopt.py](ultraoptimize/scripts/uopt.py)：单文件 Python 标准库 CLI（`probe | bench | elf | asm | pareto`，五子命令统一支持 `--format {markdown,json}` 与 `--out`），支持 `< 20 ms` 启动噪声防呆、守护进程/HIL 前置切换钩子（`--pre-baseline` / `--pre-candidate`）与内禀计时提取（`--metric-regex`）、ELF32/64、PE、Mach-O 段表与软双精度/软除法扫描、按 ELF `e_machine` 自动匹配交叉反汇编与 `nm -S` 符号区间毫秒级反汇编（含 ARMv7 NEON / Thumb-2 / AArch64 / x86 / RISC-V），并内置基于 **`Epsilon Dominance`** 与复杂度风险溢价的多格式 `Pareto Optimal` 筛选器。
  - [probe_target.sh](ultraoptimize/scripts/probe_target.sh)：纯 POSIX `/bin/sh` 板端通用探测脚本（含 `usbfs_memory_mb`、`rmem_max`/`wmem_max` 缓冲上限、`devfreq` 与防 CRLF SSH 管道提示），兼容无 Python 的精简 BusyBox / Buildroot / Yocto / OpenWrt 开发板。
- **8 份高密度正交参考剧本（`ultraoptimize/references/`）**
  - 契约与分诊：[measurement-contract.md](ultraoptimize/references/measurement-contract.md)（Amdahl 上限、Speed-of-Light / `CPE` 物理停手判据、自适应 `Input Envelope`、`Pinned Baseline Gate`、使能耦合变换与 `Epsilon Dominance`）、[bottleneck-and-isa-triage.md](ultraoptimize/references/bottleneck-and-isa-triage.md)（含 I-Cache 膨胀与忙轮询热衰减防坑）
  - 多语言与汇编反推：[c-cpp-playbook.md](ultraoptimize/references/c-cpp-playbook.md)、[rust-playbook.md](ultraoptimize/references/rust-playbook.md)、[go-playbook.md](ultraoptimize/references/go-playbook.md)、[asm-register-feedback-playbook.md](ultraoptimize/references/asm-register-feedback-playbook.md)
  - 通用硬件与 HIL 管线：[embedded-mcu-playbook.md](ultraoptimize/references/embedded-mcu-playbook.md)、[linux-sbc-and-hil-playbook.md](ultraoptimize/references/linux-sbc-and-hil-playbook.md)
- **维护期自测看门狗与病理靶场（仓库根目录 `evals/`，不随 Skill 分发）**
  - [verify_skill.py](evals/verify_skill.py)、[scenarios.json](evals/scenarios.json) 与 `evals/fixtures/`（Cortex-M4F 软双精度+MMIO 实编译靶场、C++ `AoS->SoA` 包络靶场、Rust 安全切片 BCE 靶场、Go 零分配靶场）。

## 安装与自测

```bash
mkdir -p /path/to/your-project/.agents/skills
cp -r ultraoptimize /path/to/your-project/.agents/skills/

# 维护者一键校验预算红线、Cortex-M4F 实编译靶场与 CLI 回归测试
python evals/verify_skill.py
```

演进规划见 [ROADMAP.md](ROADMAP.md)。本项目采用 [MIT](LICENSE) 许可证。
