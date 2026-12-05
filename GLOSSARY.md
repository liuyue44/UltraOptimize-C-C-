# UltraOptimize

面向跨语言（C、C++、Rust、Go）与跨硬件形态（服务器、桌面、嵌入式 Linux 板卡及裸机/RTOS 单片机）的测量驱动性能工程技能领域。

## Language

**Active Context Budget**:
单次任务激活期间实际注入代理上下文窗口的技能文档总量（入口文档与按需加载的参考剧本之和），区别于包含可执行脚本在内的磁盘分发体积。
_Avoid_: Skill size, prompt length

**Execution Track**:
按任务复杂度与系统边界划分的三档工作流深度路径（`Track A` 快速代码生成审阅、`Track B` 标准测量迭代、`Track C` 嵌入式板卡与硬件管线），用于以最小 **Active Context Budget** 匹配任务需求。
_Avoid_: Optimization mode, workflow phase

**Evidence Tier**:
性能结论所依据的代码实际运行环境保真度等级（`Cross-Built` 仅编译链接、`Host-Simulated` 宿主机或模拟器运行、`Target-Measured` 目标芯片或开发板实机测量），仅回答“代码在哪里执行”。
_Avoid_: Verification state, verification tier, hardware badge

**Workload Mode**:
基准或功能验证所使用的输入与外设数据源保真度模式（`Synthetic` 合成数据、`Replay` 录制回放、`Live-IO` 真实外设或线上实时流），与 **Evidence Tier** 正交组合以精确界定结论边界。
_Avoid_: Test mode, input mode

**Input Envelope**:
覆盖真实生产负载尺度（`Small` / `Typical` / `Large`）与关键数据分布形态（均匀、偏斜热点、碰撞退化、微突发尖峰）的代表性测试包络，防止候选方案在单一尺度或理想分布上局部过拟合。
_Avoid_: Single-point input, toy workload

**Hard Gate**:
候选方案进入多目标比选前必须全部通过的否决性硬约束（结果正确性、零丢包、无未定义行为与数据竞争、数值容差、**Input Envelope** 退化上限及显式的延迟/内存/固件体积红线），任一未满足即直接淘汰。
_Avoid_: Soft target, weighted penalty

**Pinned Baseline Gate**:
针对缺乏现成单元测试的目标代码，在改动前基于原始基线于代表性与边界输入上固化的确定性输出快照及显式数值容差，作为后续优化不可逾越的 **Hard Gate**。
_Avoid_: Spot check, post-hoc validation

**Epsilon Dominance**:
引入最小显著差异死区（$\varepsilon$）的噪声感知支配关系：当方案 A 在所有目标维度上不比方案 B 差于容差带 $\varepsilon$，且至少在一个核心维度上显著优于 $\varepsilon$ 时判定 A 支配 B，避免微小对齐字节或测量抖动引发前沿膨胀。
_Avoid_: Exact float dominance

**Pareto Optimal**:
在全部通过 **Hard Gate** 的候选方案集合中，按 **Epsilon Dominance** 与复杂度风险溢价判定不被支配的最优权衡状态。
_Avoid_: Best overall score, weighted winner
