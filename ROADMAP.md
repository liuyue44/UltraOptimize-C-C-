# ROADMAP

本文档记录 `ultraoptimize` 的已完成架构收口与后续演进方向（核心术语以 [GLOSSARY.md](GLOSSARY.md) 为准）。

## 已完成基线

- **双重体积预算与 8 剧本正交收口**：按 [ADR-0001](docs/adr/0001-dual-runtime-single-file-cli-and-context-budgets.md) 将 `SKILL.md` 压入 `<= 5 KB`、14 份散落参考文档收口为 8 份高密度正交剧本（单次 `Execution Track` 加载 `<= 3 份 / <= 18 KB`），全分发目录控制在 `<= 95 KB`。
- **正交实证模型与无单测安全闭环**：确立 `Evidence Tier`（`Cross-Built` / `Host-Simulated` / `Target-Measured`）× `Workload Mode`（`Synthetic` / `Replay` / `Live-IO`）正交矩阵，以及面向无现成单测遗留/嵌入式代码的 `Pinned Baseline Gate`。
- **零依赖工具合一与原生基准直读**：合并为 `scripts/uopt.py`（`probe | bench | elf | asm | pareto`）+ `scripts/probe_target.sh`，内置 `< 20 ms` 启动噪声防呆并原生直读 `Google Benchmark`、`Criterion` 与 `go test -bench`。
- **维护期自动看门狗**：在根目录 `evals/`（隔离于分发目录外）落地 [verify_skill.py](evals/verify_skill.py) 与 [scenarios.json](evals/scenarios.json)。

## 后续规划

### 阶段 1 可编译微靶场实跑基准集（可选扩展于 `evals/`）

在保持 `ultraoptimize/` 分发目录零膨胀前提下，于 `evals/` 下补充最小可编译 C / Rust / Go 微靶场源码，支持在开发机或远程开发板上实跑端到端 Agent 优化回归对比。

### 阶段 2 跨 Git Worktree 同机交错回归对比

为 `uopt.py bench` 增加可选的跨提交/分支自动对比辅助参数，在临时只读 Worktree 中自动构建基线与候选二进制并完成 ABBA 交错检验，进一步降低人工切换分支的摩擦。
