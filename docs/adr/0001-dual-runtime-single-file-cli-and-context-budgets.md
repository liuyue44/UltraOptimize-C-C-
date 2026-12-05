# 采用零依赖单文件双运行时工具与严格体积门禁

为兼顾跨平台宿主机（Windows / Linux / macOS）免编译开箱即用与裁剪版嵌入式 Linux 开发板（BusyBox / Buildroot / Yocto，常无 Python 或编译器）远程即跑，同时防止技能体积膨胀稀释大模型注意力，`ultraoptimize/scripts/` 固定收敛为两个零第三方依赖文件：宿主机与常规环境统一使用 Python 标准库单文件 CLI `uopt.py`（总大小 `<= 22 KB`），板端通用硬件探测独立保留纯 POSIX `/bin/sh` 脚本 `probe_target.sh`。全仓同步强制执行双重体积硬门禁（入口 `SKILL.md <= 5 KB`、单次任务按需加载参考剧本 `<= 3 份且合计 <= 18 KB`、`ultraoptimize/` 可分发目录磁盘总体积 `<= 95 KB`），并将所有维护期回归测试与评测靶场隔离在仓库根目录 `evals/` 下，不随技能目录分发。
