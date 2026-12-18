# scoop-skills

[English](README.md)

三个 Scoop bucket 的 Agent Skill：`scoop-main-plus`、`scoop-extras-plus`、`scoop-extras-cn`。它们把「上游发了新包」或「上游发了新版本」变成一条命令，也是这三个 bucket 能持续自动跟版本的原因。

设计原则、实现取舍、算法细节与流程图收在下文的[设计](#设计)一章，目录表末列可逐个直达对应小节。

先选对读者入口：**只想装软件**的 Scoop 用户不需要本仓库任何文件，直接看 [Scoop 用户快速开始](#scoop-用户快速开始)；**想参与维护 bucket** 的读者，skill 的安装与调用在其后。

## Scoop 用户快速开始

前提是本机已安装 [Scoop](https://scoop.sh)；尚未安装的话，在 PowerShell 里执行 `irm get.scoop.sh | iex`。三条命令添加三个 bucket：

```powershell
scoop bucket add main-plus   https://github.com/Scoopforge/Main-Plus
scoop bucket add extras-plus https://github.com/Scoopforge/Extras-Plus
scoop bucket add extras-cn   https://github.com/Scoopforge/Extras-CN
```

添加之后它们与官方 bucket 无异，直接装即可：

```powershell
scoop install <app>    # 包名见各 bucket README 的汇总表
```

按需选择要添加哪个：

| Bucket          | 定位                                                           | 适合谁                                     |
| :-------------- | :------------------------------------------------------------- | :----------------------------------------- |
| `main-plus`     | 官方 `main` 的 CLI 增强：几乎全部走 `bin` 分发，键序与规范从严 | 命令行工具用户                             |
| `extras-plus`   | 官方 `extras` 的桌面应用补充：快捷方式为主，英文 README        | 在 extras 里找不到的 GUI 应用的用户        |
| `extras-cn`     | 中文向：汇总表带中文显示名，另设「开源镜像」分区与纯文本镜像表 | 中文用户，以及需要镜像、网络受限的用户     |

绝大多数包带 `checkver` 与 `autoupdate`，版本由 bucket 的 Excavator 自动跟随上游提交；包清单与逐包说明以各 bucket 仓库 README 的汇总表为准，本 README 不复制数字，以免过期。

- **想要 bucket 里没有的包，或发现版本落后？** 去对应 bucket 仓库提 issue。
- **想直接提 PR？** 用下面的 skill 在本地生成或升格 manifest——写入前规则引擎会先过一遍 lint，CI 会挑的格式问题大多在提交前就被拦下。

## 给 Agent 装 skill

每个 skill 都是一个自包含的包：一份由模型按需加载的 `SKILL.md`，外加 `scripts/`（确定性的代码）、`references/`（长文档，按需读取）和 `assets/`（模板与数据，永不进入上下文）。skill 的 frontmatter 里 `name` 必须等于其目录名，否则不会被加载。

三个包是刻意做成复制式分叉的：每份都要能单独拷到另一台机器上直接用。代价是漂移，所以仓库带一道闸门 [`tools/parity_check.py`](tools/parity_check.py) 把「记得同步改」变成「不过就不让过」。

| 层级   | 路径                                  | 可用范围                         |
| :----- | :------------------------------------ | :------------------------------- |
| 用户级 | `~/.workbuddy/skills/<name>/`         | 本机所有项目                     |
| 项目级 | `<project>/.workbuddy/skills/<name>/` | 仅该项目，且随项目一起分享给他人 |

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

## 设计

三个姊妹 skill 共用一套架构：配方目录、共享库、三命令 CLI、自检，以及一个在写入前校验结果的规则引擎。

它们只在各自目标仓库的强制要求下才产生差异。两个 extras 构建是同一个 skill 移植到两个 bucket，README 约定不同、主要包形态也不同；`scoop-extras-cn` 还额外地在自己 `references/lint-rules.md` 的 divergence 节与 `references/coverage.md` 开头记录了它与 `scoop-extras-plus` 的分歧。

|             | `scoop-main-plus`          | `scoop-extras-plus`          | `scoop-extras-cn`          |
| :---------- | :------------------------- | :--------------------------- | :------------------------- |
| 目标 bucket | `$Scoop/buckets/main-plus` | `$Scoop/buckets/extras-plus` | `$Scoop/buckets/extras-cn` |
| 配方数      | 18                         | 16                           | 16                         |
| 规则数      | 25                         | 23                           | 23                         |
| README 语言 | 英文                       | 英文                         | 中文                       |

**共同形态。** 三者都对外暴露同样三条触发命令：

| 命令       | 别名    | 职责                               |
| :--------- | :------ | :--------------------------------- |
| `generate` | `gen`   | 按配方构建 manifest 并填好字段     |
| `update`   | `upd`   | 改字段、升版本、重算哈希、探测上游 |
| `lint`     | `check` | 跑规则目录并修复格式               |

除 `--checkver`、`--fetch-hash` 与 `--rehash` 外全部离线。只用 Python 标准库，且仓库的 Python 目标版本为 3.14；脚本未使用任何受版本限制的语法，因此更早的 3.x 也能解析。脚本自行推导包根目录，可从任意工作目录执行。三条命令背后是同一条管线：

```mermaid
flowchart TD
    S["解析 bucket 根目录：--repo，否则从 cwd 向上找，再否则 $Scoop/buckets/name"] --> G
    G["上游发了新包"] --> GEN["generate，别名 gen"]
    U["上游发了新版本"] --> UPD["update，别名 upd"]
    A["审计现有内容"] --> LIN["lint，别名 check"]
    GEN --> RC["配方目录 assets/recipes.jsonc"]
    RC --> RE["规则引擎，23 条规则，main-plus 为 25 条"]
    UPD --> RE
    LIN --> RE
    RE --> D{"有错误级发现吗"}
    D -->|有| X["拦住写入，force 可覆盖"]
    D -->|无| W["写入 bucket/app.json 与 README 汇总行"]
```

### 共同保证

- **bucket 根目录在运行时解析**，绝不写死。展开顺序为 `--repo <path>`、再向上遍历当前目录、最后落到 `$Scoop` 下该 bucket 自身的安装副本。任何包里的任何文件都不存展开后的 Scoop 路径，一旦出现字面量自检就会失败。
- **规则引擎先于写入运行。** 错误级发现会拦住写入，`--force` 可覆盖。`--dry-run` 预览，`--print-json` 输出结果。
- **已有键序保持不变。** `update` 只把*新增*字段插到其规范位置；要整体重排需显式 `--reorder`。
- **哈希从不凭空捏造。** 要么 `--fetch-hash` 流式下载并计算，要么 `--hash-from-file` 用磁盘上已有的包，要么运行结束打印提示，让你后续用 `bin/checkhashes.ps1` 处理。
- **README 是受控的。** 同步只碰它认得的那几张汇总表，其余列保持逐字节不变。缺少小节时会跳过同步并给出说明，而不是把文件改坏。
- **行尾全局为 CRLF。** `.editorconfig` 对 `[*]` 设了 `end_of_line = crlf`，`.gitattributes` 让工作区与之保持一致。完整的 `lint` 会遍历目录树，报出每一个不是 CRLF 的文本文件（`W112`）；这一遍是只读的，`--fix-format` 只重写 skill 自己拥有的两样东西：`bucket/*.json` 与 `README.md`。
- **不支持 32bit。** `arch` 只接受 `64bit` 与 `arm64`，因此 `url32` / `hash32` 既不接受也不产出。

写入目标永远是 `<repo>/bucket/<app>.json` 加上 README 那一行；`bin/`、`scripts/` 与 `.github/` 属于 Scoop 及各仓库 CI，绝不写入——`W112` 那一遍会读取并报告它们，但不动它们。

### scoop-main-plus 设计要点

**Main-Plus** bucket 的 manifest，以 bin 为主：40 个包里 39 个通过 `bin` 安装，且完全没有声明 `shortcuts`。出现快捷方式是例外，说明该包并非真正的 CLI 工具。未给 `--repo` 时，该 bucket 从任意工作目录都能解析到 `$Scoop/buckets/main-plus`。

`generate` 会先敲定六个问题——上游、交付内容、版本、什么进 PATH、是否真要快捷方式、README 用什么语言实现——并且是问而不是猜。这个 bucket 输出规范键序，用 `--flat-url` 折叠单架构的 `architecture` 块，并在 `references/coverage.md` 里为它的 18 个配方逐一记录入选依据。

`generate` 先问再建，哈希有三个正当来源：

```mermaid
flowchart TD
    A["generate：上游发了新包"] --> Q["六个问题先问清，绝不猜"]
    Q --> Q1["上游是谁、交付什么、版本号"]
    Q1 --> Q2["什么进 PATH、是否真要快捷方式、README 用什么语言"]
    Q2 --> R["列出配方，对照 references/recipes.md 复核"]
    R --> AR["arch 只接受 64bit 与 arm64，或用 flat-url 折叠单架构块"]
    AR --> HS{"哈希从哪来"}
    HS -->|fetch-hash| B["构建，写 bucket/app.json，同步 README 行"]
    HS -->|hash-from-file| B
    HS -->|两者都没给| HINT["命令打印 bin/checkhashes.ps1 提示"]
    HINT --> B
    B --> L["对该 app 跑一次 lint 复核"]
```

### scoop-extras-plus 设计要点

**Extras-Plus** bucket 的 manifest（56 个 manifest，面向英文）。十六个配方；README 有一张 `## ⭐️ Summary` 表横跨五个 `###` 小节，三列为 `App / Auto-Update ? / Note`。

`lint` 的目标基线是**整个 bucket 零错误级发现**，包内自检却不把它当硬断言：外部 bucket 随时会因上游提交新增错误级发现，自检照常打印明细、只记警告，失败留给包自身能修的问题。`lint` 打印实时计数而非冻结数字，因为该 bucket 会随每次 autoupdate 提交而增长。`SKILL.md` 列出了迄今发现的真实问题，每条都标出是哪个规则抓到的——URL 里钉的版本已与 `version` 不符、Scoop 不接受的 `md5:` 哈希前缀，以及若干处与 manifest 名漂移了的 README 拼写。

关于这个 bucket 的多数问题，`lint` 一个命令就能答：

```mermaid
flowchart TD
    A["关于 extras-plus 的一个问题"] --> Q{"问的是什么"}
    Q -->|哪些包漂移了| L["lint，只读，W104 直接作答，不必跑升版本"]
    Q -->|加一个新包| G["gen，16 个配方，README 行写进唯一那张 Summary 表"]
    Q -->|升一个版本| U["upd，checkver、apply、rehash"]
    L --> R["规则引擎，23 条规则"]
    G --> R
    U --> R
    R --> C["汇报；基线是零错误，所以计数是实时打印的"]
```

### scoop-extras-cn 设计要点

**Extras-CN** bucket 的 manifest（88 个 manifest，面向中文）。配方目录、构建器、规范键序都与 Extras-Plus 构建相同；差异只来自这个 bucket 实际施加的约束，`references/lint-rules.md` 的 divergence 节把它们全部列成表；命令行旗标与调用示例另放在 `references/cli.md`。

让它与众不同的几点：

- **双语描述。** 88 个 manifest 里有 57 个用中文，因此强制英文措辞的规则会对任何含 CJK 的字符串让位——句末句号检查也一并让位，因为中文句子以 `。` 结尾是正当的。
- **四列 README**（`中文名称` 在 `App` 之前），CJK 单元格按显示宽度补齐，分布在 `跨平台` / `Win 专属` / `开源镜像` 之下，另有一张两列的纯文本镜像表。
- **一条在别处是死代码的规则。** README 检查原先以英文字面标题 `## ⭐️ Summary` 为门，而本仓库写作 `## ⭐️ 总结`，于是它从未触发过。改成以「README 里有汇总表」为门之后，它翻出 35 处发现，干净地分成 17 条稳定约定与 18 处真实的 README 缺失——这很好地说明了为什么「谁也过不了的检查」比没有检查更糟。

两个上游规则修复被带进了这个构建，因为它们是潜在 bug 而非仓库特有选择：`jsonpath` / `xpath` 的正则要求，以及一个过度转义、永远匹配不上的递归删除模式。

差异最集中的地方是 README 那条路：

```mermaid
flowchart TD
    A["给 extras-cn 添加或同步一个包"] --> B{"描述是中文吗"}
    B -->|是，88 个里有 57 个| C["强制英文措辞的规则让位，句末句号检查一并让位"]
    B -->|不是| D["英文规则照常生效"]
    C --> E["同步 README 汇总行"]
    D --> E
    E --> F["四列，中文名称排在 App 之前，CJK 单元格按显示宽度补齐"]
    F --> G{"拼写与 manifest 名一致吗"}
    G -->|不一致| H["W105 触发，并报出它找到的那个拼写"]
    G -->|一致| I["行已写入，其余列逐字节不变"]
```

## fork 一致性闸门

闸门的存在是因为三包是刻意的复制式分叉：代价是一处修复漏改其余两包、而每份各自跑自己的自检照样是绿的。`tools/parity_check.py` 不 import 技能代码，也不联网、不碰 `$Scoop`，纯文件系统 + 哈希 + 正则，因此结果确定、可离线复跑。五层比对：

| 层             | 比什么                                                   | 失败含义                                                         |
| :------------- | :------------------------------------------------------- | :--------------------------------------------------------------- |
| symbol-present | 各 fork 必须存在的标记（缓存、`--profile`、rehash 顺序） | 任一 fork 丢了标记即硬失败，这层钉住传播                         |
| value-parity   | 逐 fork 抽出的规范值：规则 id 集合、`$Scoop` 查找、关键签名 | 未记账的分歧即失败；已记账的大声警告，已统一的记账报出来要求退役 |
| doc-parity     | 同族 `SKILL.md` 的标题层级序列，与它索引的 `references/*.md` | 加一节忘了另两份即失败；措辞差异不算漂移                         |
| core-parity    | `sm_lib.py` 里应逐字节相同的函数与赋值集合               | 一处改动没同步到另外两包即失败                                   |
| inventory      | 每个带 `SKILL.md` 的目录是否被两份 README 索引           | 漏登记或改名后索引没跟上；前四层全绿时只有它会红                 |

退出码与各 skill 自身的口径一致：`0` 表示一致（只有已记账分歧的警告也算绿），`1` 表示有漂移。在仓库根执行 `python tools/parity_check.py`；输出末尾一行给出「失败 / 已记账分歧 / 提示」的计数。

## 维护这三个 skill

不装 Agent 也能直接用这三条命令：确定性逻辑全在 `scripts/scoop_manifest.py`，仅依赖 Python 标准库，从任意目录都能执行，bucket 根目录按 `--repo`、cwd 向上查找、`$Scoop/buckets/<name>` 的顺序解析：

```bash
python scoop-main-plus/scripts/scoop_manifest.py lint
python scoop-extras-cn/scripts/scoop_manifest.py upd --all --checkver --apply --rehash
```

每个包都能离线自检，且完全离线、不碰网络：

```bash
python scoop-main-plus/scripts/sm_selftest.py
python scoop-extras-plus/scripts/sm_selftest.py
python scoop-extras-cn/scripts/sm_selftest.py
```

三包的同源脚本、lint 规则集与文档骨架由闸门核对（见 [fork 一致性闸门](#fork-一致性闸门)），在仓库根执行：

```bash
python tools/parity_check.py     # 0 = 一致，1 = 有漂移
```

**绝不要给 Scoop 系 skill 添加 `.json` 数据文件。** bucket CI 会把仓库里每个*变更过的* `.json` 都拿去按 Scoop 的 manifest schema 校验——而且是全仓库范围的，因为变更文件列表忽略了它的路径过滤。skill 里一个非 manifest 的 `.json` 就会让 CI 变红。这就是配方目录以 `assets/recipes.jsonc` 交付的原因：`.jsonc` 后缀是刻意的规避，而其内容保持严格 JSON，不使用注释。

**绝不要把机器本地绝对路径写进 skill。** 包会被复制和移植，硬编码路径在复制的那一刻就变错。引用 skill 自身用 `<this skill dir>` 占位符，引用家目录用 `~`，工具与环境位置一律运行时解析；任何文件里都不该出现展开后的 Scoop 路径，自检会为此兜底。

## 目录

| Skill                                     | 一句话                         | 设计                                 |
| :---------------------------------------- | :----------------------------- | :----------------------------------- |
| [`scoop-main-plus`](#scoop-main-plus)     | Main-Plus bucket 的 manifest   | [设计](#scoop-main-plus-设计要点)    |
| [`scoop-extras-plus`](#scoop-extras-plus) | Extras-Plus bucket 的 manifest | [设计](#scoop-extras-plus-设计要点)  |
| [`scoop-extras-cn`](#scoop-extras-cn)     | Extras-CN bucket 的 manifest   | [设计](#scoop-extras-cn-设计要点)    |
