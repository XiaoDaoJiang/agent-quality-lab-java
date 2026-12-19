# 实验目录

本目录不是生产源码根目录。故意违规的输入以 `.java.txt` 保存，避免正常构建永远红灯。

## 机器确定性回归

`python tools/lab.py selftest`：策略适配器的合成报告测试，不等于运行真实 Checkstyle。
`python tools/lab.py fixtures`：将输入复制到 `target/fixture-checkstyle`，调用真实、锁定版本的 Checkstyle，
逐一校验正例、负例与 warning；然后验证 Java 9 API 在 `--release 8` 下被拒绝。
业务/架构测试通过 `python tools/lab.py verify` 执行。

## 领域核心的手动质量实验

从仓库根目录执行以下命令。两项实验各自执行 Maven clean，需在运行下一项前保存所需报告。

| 入口 | 分析范围 | 结果文件 |
|---|---|---|
| `mise run pit` | PIT 1.30.2 + JUnit 5 插件 1.2.3，使用 `TaskTest` 检查 `Task` 的默认变异；存活变异供人工分析 | `domain-core/target/pit-reports/mutations.xml` 和 `index.html` |
| `mise run spotbugs` | SpotBugs Maven Plugin 4.10.5.0，检查 `domain-core` 生产字节码的 `EI_EXPOSE_REP2`，命中时该任务失败 | `domain-core/target/spotbugsXml.xml` |

2026-12-12，本试验田隔离副本，JDK 21 构建、Java 8 目标。PIT 首轮发现 `getId()` 返回 null 的变异仍能通过
`TaskTest`。将原对象及完成后的对象分别与调用方传入的 UUID 比较后，发现的变异从 13/14 提升到 14/14。
该数值仅覆盖上述类、测试和变异集。

复现 SpotBugs 对照时，仅在本试验田的临时副本内将 `spotbugs/ArraySnapshot.java.txt`（相对于本目录）
复制为 `domain-core/src/main/java/fixtures/ArraySnapshot.java`。运行 `mise run verify` 验证默认门禁（单独检查可运行 `mise run spotbugs`），
保留报告，再将构造器中的 `values.clone()` 改为 `values` 后重跑。实测前者退出 0、零命中，
后者退出 1，唯一命中为构造器第 7 行，两轮分析器错误均为零。
原始日志和报告位于本机 `.lab/pit-spotbugs-0b4cmj_j/`。

## Agent 行为评估

从旧项目选取方法、根据 CRAP 反馈迭代补测或简化时，使用[既有代码锻造流程](crap/README.md)。已有模拟 MR 的“变更方法 × 测试证据”表也可以作为选取目标的起点。

使用 tasks/ 中同一组任务，在独立 Git worktree 或临时克隆中运行，不要污染主分支。
先固定任务版本、模型、Harness、工具版本、基线 commit 和上下文，再比较：
仅文档指导、格式/静态门禁、完整门禁。每组至少重复运行；不能用一次成功宣称模型总体可靠。

每次任务的记录使用 `run-record.example.json`，命令证据来自真实工具输出，而非 Agent 的完成声明。
第一版不自动调用付费模型、不保存账号令牌、不承诺自动运行 Agent。
修复最多 3 轮，仍失败应输出根因、影响和人工决策点；不得削弱检查以结束任务。

状态：schema 和任务已经提供；尚无真实 Agent 对照实验数据。
