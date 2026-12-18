# scoop-skills

[English](README.en.md) · [设计说明](docs/design.md)

三个 Scoop bucket 的 Agent Skill：`scoop-main-plus`、`scoop-extras-plus`、`scoop-extras-cn`。它们把「上游发了新包」或「上游发了新版本」变成一条命令。

设计原则、实现取舍、算法细节与流程图收在 [docs/design.md](docs/design.md)，目录表末列可逐个直达对应小节。

每个 skill 都是一个自包含的包：一份由模型按需加载的 `SKILL.md`，外加 `scripts/`（确定性的代码）、`references/`（长文档，按需读取）和 `assets/`（模板与数据，永不进入上下文）。skill 的 frontmatter 里 `name` 必须等于其目录名，否则不会被加载。

三个包是刻意做成复制式分叉的：每份都要能单独拷到另一台机器上直接用。代价是漂移，所以仓库带一道闸门 [`tools/parity_check.py`](tools/parity_check.py) 把「记得同步改」变成「不过就不让过」。

| 层级   | 路径                                  | 可用范围                         |
| :----- | :------------------------------------ | :------------------------------- |
| 用户级 | `~/.workbuddy/skills/<name>/`         | 本机所有项目                     |
| 项目级 | `<project>/.workbuddy/skills/<name>/` | 仅该项目，且随项目一起分享给他人 |

## 安装 skill

最简做法是复制——应用会在每次启动时扫描目录树，因此单纯复制即可生效：

```bash
cp -r <skill> ~/.workbuddy/skills/<skill>            # 用户级，所有项目可用
cp -r <skill> <project>/.workbuddy/skills/<skill>    # 项目级，仅该仓库可用
```

若想只保留一份可编辑的副本，用链接指向它而不是复制：

```powershell
# Windows：目录 junction 不需要管理员权限
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\<skill>" -Target "<repo>\<skill>"
```

```bash
# macOS / Linux
ln -s "<repo>/<skill>" ~/.workbuddy/skills/<skill>
```

## 调用 skill

这些 skill 都不需要显式命令来触发，是拿你的措辞去匹配 `description` 及其触发词，从而决定加载哪一个。由此推出两件事：**用 skill 已经列出的词汇来表述需求**，是让它被加载的关键；而当一句话可能落在多个 skill 上时，**直接点名**才是强制指定它的手段。

下面的例子都用各 skill 自己的触发词，同时给出它将要构造的调用形式。

### scoop-main-plus

触发词：*scoop manifest、generate / update / lint manifest、checkver、autoupdate、hash、version bump、Excavator、main-plus、scoop-main-plus。*

```text
给 main-plus 加上新版 ripgrep 的 manifest。
```

```text
把 main-plus 里所有包都升一遍版本并重算 hash。
```

```text
检查一下 main-plus bucket。
```

底层对应的是 `gen --name <app> --recipe <recipe>`、`upd --all --checkver --apply --rehash` 和 `lint`；不传 `--repo` 时 bucket 从 `$Scoop` 解析。

### scoop-extras-plus

触发词：与 main-plus 同一组，把 *main-plus* 换成 *scoop-extras-plus*。

```text
给新版 IsoBuster 加一个 manifest。
```

```text
extras-plus 里哪些包的版本和 URL 已经对不上了？
```

```text
把我刚加的那几个包同步进 README 总结表。
```

第二条是 lint 规则能直接回答的只读问题（`W104`），比跑一次版本升格审计更省事。

### scoop-extras-cn

触发词：与上面同一组，再加 *extras-cn* 与 *scoop-extras-cn*，以及中文形式 *生成 / 更新 / 检查 manifest。*

```text
给 extras-cn 加一个新包，中文名是「飞书」。
```

```text
检查一下 extras-cn 的 README 总结表，哪些包没列进去？
```

```text
把 extras-cn 里所有包检查一遍，并把格式问题修掉。
```

第一条会用到这个 bucket 独有的四列 README 与 `中文名称` 单元格；第二条会命中 `W105`，它的提示会报出实际找到的拼写，这正是让"展示名与 manifest 名不一致"这类问题无需手工翻 README 就能定位的原因。

## 维护这三个 skill

每个包都能离线自检，且完全离线、不碰网络：

```bash
python scoop-main-plus/scripts/sm_selftest.py
python scoop-extras-plus/scripts/sm_selftest.py
python scoop-extras-cn/scripts/sm_selftest.py
```

三包的同源脚本、lint 规则集与文档骨架由闸门核对，在仓库根执行：

```bash
python tools/parity_check.py     # 0 = 一致，1 = 有漂移
```

**绝不要给 Scoop 系 skill 添加 `.json` 数据文件。** bucket CI 会把仓库里每个*变更过的* `.json` 都拿去按 Scoop 的 manifest schema 校验——而且是全仓库范围的，因为变更文件列表忽略了它的路径过滤。skill 里一个非 manifest 的 `.json` 就会让 CI 变红。这就是配方目录以 `assets/recipes.jsonc` 交付的原因：`.jsonc` 后缀是刻意的规避，而其内容保持严格 JSON，不使用注释。

**绝不要把机器本地绝对路径写进 skill。** 包会被复制和移植，硬编码路径在复制的那一刻就变错。引用 skill 自身用 `<this skill dir>` 占位符，引用家目录用 `~`，工具与环境位置一律运行时解析；任何文件里都不该出现展开后的 Scoop 路径，自检会为此兜底。

## 目录

| Skill                                     | 一句话                         | 设计                                     |
| :---------------------------------------- | :----------------------------- | :--------------------------------------- |
| [`scoop-main-plus`](#scoop-main-plus)     | Main-Plus bucket 的 manifest   | [设计](docs/design.md#scoop-main-plus)   |
| [`scoop-extras-plus`](#scoop-extras-plus) | Extras-Plus bucket 的 manifest | [设计](docs/design.md#scoop-extras-plus) |
| [`scoop-extras-cn`](#scoop-extras-cn)     | Extras-CN bucket 的 manifest   | [设计](docs/design.md#scoop-extras-cn)   |
