# Domain Docs（领域文档）

本仓库采用**单上下文（single-context）**布局（根目录 `GLOSSARY.md` 与 `docs/adr/`）。

本文档规定工程技能在探索代码库时如何消费本仓库的领域文档。

## 探索代码前先读取

- 仓库根目录的 **`GLOSSARY.md`**；若存在 **`GLOSSARY-MAP.md`**，则按其索引读取与当前主题相关的各上下文 `GLOSSARY.md`。
- **`docs/adr/`**：阅读涉及即将改动区域的架构决策记录（ADR）。在多上下文仓库中，同时检查 `src/<context>/docs/adr/` 下的局部上下文决策。

若上述文件尚不存在，**静默继续即可**，不要报错提醒缺失，也不要建议提前创建空文件。等术语或架构决策真正敲定时，由 `/domain-modeling` 技能按需延迟创建。

## 目录结构

单上下文仓库（绝大多数仓库，本仓库采用此结构）：

```
/
├── GLOSSARY.md
├── docs/adr/
│   ├── 0001-event-sourced-orders.md
│   └── 0002-postgres-for-write-model.md
└── src/
```

多上下文仓库（根目录存在 `GLOSSARY-MAP.md` 时）：

```
/
├── GLOSSARY-MAP.md
├── docs/adr/                          ← 系统级架构决策
└── src/
    ├── ordering/
    │   ├── GLOSSARY.md
    │   └── docs/adr/                  ← 子上下文专属决策
    └── billing/
        ├── GLOSSARY.md
        └── docs/adr/
```

## 遵循术语表词汇

在输出中提及领域概念时（如工单标题、重构提案、排查假设、测试命名等），必须使用 `GLOSSARY.md` 中定义的标准术语，不要擅自替换为术语表明确规避的同义词。

如果所需概念尚未收入术语表，这通常意味着两种情况之一：你正在引入项目并不使用的生造词（应重新斟酌），或术语表存在真实缺口（记录下来供后续 `/domain-modeling` 补充）。

## 显式标注 ADR 冲突

如果你的方案或输出与已有 ADR 相冲突，必须显式指明，禁止静默覆盖：

> _与 ADR-0007（事件溯源订单模型）冲突，但值得重新讨论，因为……_
