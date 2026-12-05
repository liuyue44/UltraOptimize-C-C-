# Issue tracker: GitHub

本仓库的规格说明（Spec）与任务工单均作为 GitHub Issues 管理，所有操作统一使用 `gh` CLI。

## 操作约定

- **创建 Issue**：`gh issue create --title "..." --body "..."`。多行正文使用 heredoc。
- **读取 Issue**：`gh issue view <number> --json number,title,body,labels,comments`。
- **列出 Issue**：`gh issue list --state open --json number,title,body,labels,comments --jq '[.[] | {number, title, body, labels: [.labels[].name], comments: [.comments[].body]}]'`，按需配合 `--label` 与 `--state` 过滤。
- **建立父子 Issue 关系**：创建时使用 `gh issue create --parent <parent> ...`，或事后执行 `gh issue edit <parent> --add-sub-issue <child>`（需 `gh` 2.94+）。旧版 `gh` 可调用 `gh api --method POST repos/<owner>/<repo>/issues/<parent>/sub_issues -F sub_issue_id=<child-db-id>`（传入数据库数字 ID，见下方**阻塞依赖**）。若仓库未启用子 Issue，则在子 Issue 正文顶部写明 `Part of #<parent>`。
- **阻塞依赖（Blocking）**：优先使用 GitHub 原生 **issue dependencies**（在界面可见且为标准形态）。添加依赖：`gh issue create --blocked-by <n>,<n> ...` 或 `gh issue edit <child> --add-blocked-by <blocker>`（需 `gh` 2.94+）。旧版 `gh` 可调用 `gh api --method POST repos/<owner>/<repo>/issues/<child>/dependencies/blocked_by -F issue_id=<blocker-db-id>`，其中 `<blocker-db-id>` 是前置 Issue 的数字**数据库 ID**（通过 `gh api repos/<owner>/<repo>/issues/<n> --jq .id` 获取，**不是** `#number` 或 `node_id`）。若原生依赖不可用，则退回在子 Issue 正文顶部写 `Blocked by: #<n>, #<n>`。当所有前置阻塞 Issue 均已关闭时，当前工单视为解除阻塞。
- **统计未关闭的前置阻塞数**：`gh api repos/<owner>/<repo>/issues/<n> --jq .issue_dependencies_summary.blocked_by`（仅统计 open 状态阻塞项，为 `0` 表示可开始）。`gh issue view <n> --json blockedBy` 会包含已关闭项，需加过滤：`--jq '[.blockedBy.nodes[] | select(.state == "OPEN")] | length'`。
- **评论 Issue**：`gh issue comment <number> --body "..."`。
- **增删标签**：`gh issue edit <number> --add-label "..."` / `--remove-label "..."`。
- **关闭 Issue**：先用 `gh issue comment <number> --body "..."` 发出结项说明，再执行 `gh issue close <number>`（对已关闭的 Issue 执行 `gh issue close --comment` 会丢弃评论且仍返回退出码 0）。

目标仓库默认由 `git remote -v` 自动推断，`gh` 在仓库目录内执行时会自动识别。

仅允许在用户自己的仓库中创建 Issue，禁止向 `mattpocock/skills` 提交（除非用户本人拥有该仓库）。若当前仓库为 fork，由于 `gh` 可能默认指向原上游仓库，每次会话首次执行 `gh issue create` 前需先运行 `gh repo view --json nameWithOwner` 核对目标，如非用户自己的仓库必须先向用户确认。

## 将 Pull Request 作为分流入口

**PRs as a request surface: no.** _（如需将外部 PR 视为功能请求纳入分流队列，请改为 `yes`；`/triage` 会读取该标记。）_

当设为 `yes` 时，PR 沿用与 Issue 相同的标签和状态，改用对应的 `gh pr` 命令：

- **读取 PR**：先执行 `gh pr view <number>`，再执行 `gh pr view <number> --comments`（非 TTY 环境下 `--comments` 仅输出评论而不含正文），改动差异用 `gh pr diff <number>`。
- **列出待分流的外部 PR**：`gh api --paginate 'repos/{owner}/{repo}/pulls?state=open' --jq '.[] | select(.author_association | IN("OWNER","MEMBER","COLLABORATOR") | not) | {number, title, author: .user.login, author_association, labels: [.labels[].name]}'`。
- **评论 / 标签 / 关闭**：`gh pr comment`、`gh pr edit --add-label`/`--remove-label`、`gh pr close`。

GitHub 的 Issue 与 PR 共用同一套编号空间，单独出现的 `#42` 可能是二者之一：先用 `gh pr view 42` 解析，不存在时再回退到 `gh issue view 42`。

## 当技能要求“发布到 Issue Tracker”时

创建一个 GitHub Issue。

## 当技能要求“拉取相关工单”时

按上方**读取 Issue**约定读取对应 Issue。

## Wayfinder 探索操作

供 `/wayfinder` 使用。**决策地图（Map）**对应一个主 Issue，下面每个**决策工单（Child ticket）**对应一个子 Issue。

- **地图（Map）**：带 `wayfinder:map` 标签的单个主 Issue，正文维护 Notes / Decisions-so-far / Fog。创建命令：`gh issue create --label wayfinder:map`。
- **子工单（Child ticket）**：作为 GitHub 子 Issue 关联到主地图（见上方**建立父子 Issue 关系**）。若未启用子 Issue，则将子工单加入主地图正文的任务列表，并在子工单正文顶部写明 `Part of #<map>`。标签格式为 `wayfinder:<type>`（`research`/`prototype`/`grilling`/`task`）；认领后指派给执行者。
- **阻塞依赖**：遵循上方操作约定中的**阻塞依赖（Blocking）**。
- **未阻塞前沿查询（Frontier）**：按主地图顺序筛选 open、无指派人且未关闭前置阻塞数为 0 的子 Issue，取第一条：`gh api --paginate repos/{owner}/{repo}/issues/<map>/sub_issues --jq '.[] | select(.state == "open" and (.assignees | length) == 0 and .issue_dependencies_summary.blocked_by == 0) | "#\(.number) \(.title)"'`。未启用子 Issue 时，改从主地图的任务列表读取，并排除已有指派人或 `Blocked by` 中仍有未关闭 Issue 的条目。
- **认领（Claim）**：执行 `gh issue edit <n> --add-assignee @me`，作为会话的首次写入操作。
- **解决（Resolve）**：先用 `gh issue comment <n> --body "<answer>"` 记录结论，再执行 `gh issue close <n>`，最后把结论摘要与链接追加到主地图的 Decisions-so-far 中。
