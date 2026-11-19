# UltraOptimize C/C++

`ultraoptimize-c-cpp` 是面向 Codex 的 C/C++ 性能工程 Skill。

本仓库首提交交付 v1.1 校验版 Skill 材料。当前仓库只提供方法、准则与模板，不承诺自动加速。

## v1.1 已交付内容

`ultraoptimize-c-cpp/` 目录包含一份工作流定义、一份原生说明和 8 份参考文档。

- [SKILL.md](ultraoptimize-c-cpp/SKILL.md) 定义执行流程与约束。
- [原始 README](ultraoptimize-c-cpp/README.md) 说明 Skill 的初始结构。
- [benchmark-protocol.md](ultraoptimize-c-cpp/references/benchmark-protocol.md) 规范基线测量、正确性检查和可复现比较。
- [interface-integration-playbook.md](ultraoptimize-c-cpp/references/interface-integration-playbook.md) 提供 C/C++ SDK、API、ABI 与接口集成指南。
- [objective-profile-template.md](ultraoptimize-c-cpp/references/objective-profile-template.md) 记录吞吐、尾延迟和内存等优化目标。
- [optimization-log-template.md](ultraoptimize-c-cpp/references/optimization-log-template.md) 记录每轮改动与实测结果。
- `ultraoptimize-c-cpp/references/` 下还包含其余 4 份配套参考文档。

## 当前能力

- 根据真实任务选定吞吐、尾延迟或内存等目标。一次可设置多个目标。
- 区分硬约束与偏好。改动前先测基线并检查正确性。
- 基于可复现的指标比较不同改动，不凭经验做结论。
- 覆盖跨架构决策、C/C++ SDK、API、ABI 与接口集成方法。
- 提供 mock、回放和实机测试的通用方法指南。

## 仓库边界

本仓库本次只发布 Skill 和方法文档。仓库内没有打包单独的 Runner 工具。

仓库也不包含可公开复现的项目性能结果。资料存在不等于目标平台、设备或基准结果已经验证。

文档不评价具体用户项目的本地实现或验证状况。

## 安装与使用

将完整的 `ultraoptimize-c-cpp/` 目录复制到目标项目的 `.agents/skills/` 下。目录内必须保留 `SKILL.md` 和 `references/`。

```bash
mkdir -p /path/to/your-project/.agents/skills
cp -r ultraoptimize-c-cpp /path/to/your-project/.agents/skills/
```

复制完成后，目录结构如下。

```text
your-project/
└── .agents/
    └── skills/
        └── ultraoptimize-c-cpp/
            ├── SKILL.md
            └── references/
```

在该项目的 Codex 会话中输入以下命令即可调用。

```text
$ultraoptimize-c-cpp
```

## 后续规划

后续演进方向和各阶段验收标准见 [ROADMAP.md](ROADMAP.md)。

## 许可证

本项目采用 [MIT](LICENSE) 许可证。
