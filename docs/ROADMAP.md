# 渐进路线与完成定义

## M0：单应用 Java 8 试验田

[x] 单一 Spring Boot 应用 + 无 Spring 领域核心；所有源码目标 Java 8。
[x] 构建宿主 JDK 21+，所有生产和测试源码/API/字节码保持 Java 8；检查器与应用运行时分离。
[x] 不可变状态机、原子内存存储、HTTP 契约及架构测试。
[x] 原始 finding 可见的限时 warning/baseline 政策与离线回归测试。
[x] 真实检查器负例脚本、Agent 任务集、CI 模板与人审配置说明。
[x] 默认工具链本机矩阵通过。PR #1 的 `9d8ba61` 和合并提交 `ce9634f` 均通过远程 `quality-gate`，见 [验收记录](DELIVERY-VALIDATION.md)。
[x] JDK 25 compile-only 与 Java 8 字节码审计（本机实测，见 DELIVERY-VALIDATION.md）。
[ ] 远程仓库分支保护、真实 CODEOWNERS、环境审批配置。

“有配置/代码”与“已经在目标环境通过”是两种状态，不能混写。

## M1：跑通闭环

在 JDK 21 运行 format → verify → fixtures，分别将全量 Java 测试与 HTTP smoke 交给 Java 8、11、17、21；在 JDK 25 运行
compile-only。
修正配置不一致必须保留原始失败证据并通过规则审查；不能全局关闭检查。
随后做第一个 Codex 任务，记录首次通过与修复轮数。
通过标准：故意违规能稳定阻断、合法例外可见、过期/漏扫能阻断、合法代码不会误阻断。

## M2：迁移一个真实旧模块

只引入一个真实业务链、有限规则与受审 baseline。保持原 Java 8 运行时和 Spring 版本不动。
记录历史/新增问题、无关 Diff 与人审时间。没有收益数据就不扩大部署。

## M3：增加缺陷与业务约束

[x] PMD 7.30.0 的 `BrokenNullCheck` 已在本试验田独立验证。固定发行包 SHA-256 为
`14fbf34dbcb51e895e27c33898cd6d7e9d028b1cc22ae23a5e8b100f7538446e`。
用 JDK 21 运行 `python experiments/pmd/evaluate.py --pmd <PMD启动器路径>`，按 Java 8 分析。
2026-12-12 实测：现有 Checkstyle 在两份样例上均无诊断；PMD 在错误空值判断的第 5 行报错（退出 4），
正确样例及两个模块的 23 个源码和测试文件均无命中（退出 0）。实验入口退出 0，各次原始 XML 留在 `.lab/pmd-evaluation/`。
默认 `verify` 现通过 Maven PMD Plugin 执行同一条规则，覆盖生产和测试源码。PMD 作为构建插件依赖，规则变更待独立人审。

根据真实漏检选择 P3C/PMD、SpotBugs 或其他分析器。扩展之前先设计原始报告、可信运行状态、正反例和适用豁免政策，并核对分析器是否能在
当前构建宿主 JDK 21 启动，并验证分析器不会进入应用依赖或提高应用运行时下限。

## M4：评估自进化质量

模型/Harness/提示词/工具变动时用相同任务集重复评估；测量误报、回退与重复缺陷，而不仅是 PR 数量。
从事故与 Review 反馈新增反例；Agent 提交规则改进 PR，维护者审核后升级。
不启用无条件自动合并、不赋予 Agent 改质量阈值/审批自己/自动续期例外的能力。
