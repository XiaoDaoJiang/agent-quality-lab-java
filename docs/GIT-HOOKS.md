# 启用本地自动检查

先完成工具链初始化，运行 `mise run doctor`。工具缺失时按 [mise 初始化说明](MISE.md)处理。
本地 Hook 的实现、测试及任务声明需要独立人类政策审查，审查后再在日常仓库安装。

## 配置 IDEA 保存格式化

1. 按 `Ctrl+Alt+S`，搜索 `Eclipse Formatter`。
2. 使用项目专属 Eclipse 配置，选择 `config/formatter/eclipse-codestyle.xml` 和 `P3C-CodeStyle`。
3. 打开 `Settings → Tools → Actions on Save`，启用 `Reformat code`，把文件类型限定为 Java。
4. 修改一个 Java 文件并保存，确认格式化结果与 `mise run format` 一致。

保存时只运行格式化。完整 Maven 检查由 Git Hook 执行。
当前项目已存在 Eclipse Formatter XML 配置，但本次没有代替用户启用或实测保存动作。
IDEA 原生的导入整理可能与 Spotless 的导入顺序不同，未验证一致前不要同时启用 `Optimize imports`。

## 安装当前仓库的 Git Hook

```text
mise run hooks:install
```

安装器只配置当前仓库。已有其他 `core.hooksPath` 或自定义 Hook 时，安装器停止，不覆盖原配置。
同一项目重复安装不重复增加 Hook。不修改全局 Git 配置。
在 IDEA 内提交和推送时也由 Git 触发 Hook，IDEA 启动环境须能找到 `mise`。

## 提交前检查暂存内容

按通常流程暂存并提交。

```text
git add <准备提交的文件>
git commit
```

`pre-commit` 将实际暂存树复制到隔离目录，再执行 `mise run verify`。
该入口执行治理工具自测、完整 Maven 构建、Java 测试、静态与架构检查、覆盖率检查及产物审计。
它不自动格式化、不自动暂存，也不修改当前工作区。
部分暂存的文件按暂存版本检查，未暂存的修复不能使错误暂存版本通过。

如果格式检查失败，先运行 `mise run format`，检查 diff 并重新暂存，再重试提交。
缺工具、缺对象或任一检查失败都会阻断提交。

## 推送前执行完整矩阵

按通常流程推送。

```text
git push
```

`pre-push` 读取 Git 提供的 ref 更新，对每个不同的待推送 commit 依次执行 `mise run config:check` 和 `mise run matrix`。
检查对象来自待推送 ref，不假设它等于当前 `HEAD`。
同一 commit 的重复 ref 更新只执行一次。只删除远程 ref 时没有待检查代码，不执行构建。

矩阵在 JDK 21 构建，将全量 Java 测试、fixtures 和 HTTP 冒烟分别交给 Java 8、11、17、21。
最后在 JDK 25 编译、打包并审计 Java 8 字节码，不在 JDK 25 运行应用。
完整矩阵比单次 `verify` 更耗时，不使用成功缓存或跳过开关。

## 查看失败证据

每次 Hook 检查的清单、原始日志和复制的工具报告保存在 `.lab/hook-runs/`。
清单绑定被检查的 tree、commit、任务和退出结果。系统临时目录中的构建副本在检查结束后清理。
本机被忽略的 mise 覆盖配置用于复用现有工具安装，清单记录其哈希，不打印配置内容。

`.lab` 不随 Git 提交，需要另外保留验收证据。Hook 不自动清理历史报告，长期使用会增加磁盘占用。
本机配置和 Hook 都可被本机用户修改，不能代替服务器端 `quality-gate`、分支保护与独立人审。

## 停用本项目的 Hook

先确认当前仓库仍使用本项目的 Hook 目录。

```text
git config --local --get core.hooksPath
```

仅当输出为 `tools/git-hooks` 时，移除本项目设置。

```text
git config --local --unset core.hooksPath
```

不要用此操作覆盖或停用其他工具的 Hook。
