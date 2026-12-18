# scoop-skills

[English](README.md)

针对 Scoop bucket 的 Agent Skill。它们把「上游发了新包」或「上游发了新版本」变成一条命令，也是这三个 bucket 能持续自动跟版本的原因。

设计原则、实现取舍、算法细节与流程图收在下文的[设计](#设计)一章，目录表末列可逐个直达对应小节。

- **只想装软件**的 Scoop 用户不需要本仓库任何文件，直接看 [Scoop 用户快速开始](#scoop-用户快速开始)
- **想参与维护 bucket** 的读者，skill 的安装与调用在其后。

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

| Bucket        | 定位                                                           | 适合谁                                 |
| :------------ | :------------------------------------------------------------- | :------------------------------------- |
| `main-plus`   | 官方 `main` 的 CLI 增强：几乎全部走 `bin` 分发，键序与规范从严 | 命令行工具用户                         |
| `extras-plus` | 官方 `extras` 的桌面应用补充：快捷方式为主，英文 README        | 在 extras 里找不到的 GUI 应用的用户    |
| `extras-cn`   | 中文向：汇总表带中文显示名，另设「开源镜像」分区与纯文本镜像表 | 中文用户，以及需要镜像、网络受限的用户 |

绝大多数包带 `checkver` 与 `autoupdate`，版本由 bucket 的 Excavator 自动跟随上游提交；包清单与逐包说明以各 bucket 仓库 README 的汇总表为准，本 README 不复制数字，以免过期。

- **想要 bucket 里没有的包，或发现版本落后？** 去对应 bucket 仓库提 issue。
- **想直接提 PR？** 用下面的 skill 在本地生成或升格 manifest——写入前规则引擎会先过一遍 lint，CI 会挑的格式问题大多在提交前就被拦下。

## 给 Agent 装 skill

仓库现在只有**一个**包：`scoop-manifest`。三个 bucket 是运行时 profile，而不是三个 skill：每条命令通过 `--bucket <main-plus|extras-plus|extras-cn>` 选择目标。包是自包含的——只用标准库，没有包外共享文件。

| 层级   | 路径                                          | 可用范围     |
| :----- | :-------------------------------------------- | :----------- |
| 用户级 | `~/.workbuddy/skills/scoop-manifest/`         | 本机所有项目 |
| 项目级 | `<project>/.workbuddy/skills/scoop-manifest/` | 仅该项目     |

```bash
cp -r scoop-manifest ~/.workbuddy/skills/scoop-manifest
```

```powershell
# Windows：目录 junction 不需要管理员权限
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\scoop-manifest" -Target "<repo>\scoop-manifest"
```

```bash
# macOS / Linux
ln -s "<repo>/scoop-manifest" ~/.workbuddy/skills/scoop-manifest
```

旧的 `scoop-main-plus`、`scoop-extras-plus`、`scoop-extras-cn` 三个包已退役：升级时请同时从仓库和全局 skill 目录移除。

## 调用 skill

触发词对三个 bucket 通用：*scoop manifest、generate / update / lint manifest、checkver、autoupdate、hash、version bump、Excavator*，再加上 bucket 名。因为一个 skill 服务三个目标，**请求里要点名 bucket**。

### scoop-manifest

```text
给 main-plus 加上新版 ripgrep 的 manifest。
```

```text
extras-plus 里哪些包的版本和 URL 已经对不上了？只做 lint，别改文件。
```

```text
给 extras-cn 加一个新包，中文名是「飞书」，并把 README 总结表同步好。
```

它们分别对应 `gen --name <app> --recipe <recipe>`、`lint` 和 `gen ... --section 跨平台 --readme`。Bucket 选择优先级：显式 `--bucket`，其次从 `--repo` 或 cwd 推断，最后取唯一已安装的 bucket；无法唯一确定时拒绝执行，绝不猜：

```bash
python scripts/scoop_manifest.py --bucket main-plus lint
python scripts/scoop_manifest.py --bucket extras-cn gen --name myapp --recipe github-portable-zip --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 <url> --section 跨平台 --dry-run
python scripts/scoop_manifest.py --bucket extras-plus upd --all --checkver --apply --rehash
```

## 设计

一套架构、三个 bucket profile：配方目录、共享库、三命令 CLI、自检，以及写入前运行的规则引擎。core 在 `scripts/sm_core.py`；每个 profile 在运行时注入自己的覆盖函数与配方增量。注入后会重绑 `BUILDERS` 与 `LINT_RULES`，使它们指向当前 profile 的函数。

|          | `main-plus`               | `extras-plus`  | `extras-cn`                    |
| :------- | :------------------------ | :------------- | :----------------------------- |
| 规则数   | 25                        | 23             | 23                             |
| 配方数   | 18                        | 16             | 16                             |
| 仓库定位 | cwd 优先，再落到 `$Scoop` | 已安装副本优先 | 已安装副本优先                 |
| README   | 英文，三列                | 英文，五个小节 | 中文，四列含「中文名称」       |
| 描述规则 | 英文                      | 英文           | CJK 描述豁免英文措辞与句号规则 |

```mermaid
flowchart TD
    B["--bucket 选择 profile：main-plus / extras-plus / extras-cn"] --> S["解析 bucket 根目录：--repo、cwd、$Scoop"]
    S --> G["generate / gen"] --> R["共享配方 + profile 增量"]
    S --> U["update / upd"] --> R
    S --> L["lint / check"] --> R
    R --> E{"有错误级发现吗"}
    E -->|有| X["拦住写入，--force 可覆盖"]
    E -->|无| W["写入 bucket/app.json 与对应 README 行"]
```

### 共同保证

- **bucket 根目录在运行时解析**，绝不写死：`--repo`、cwd 向上查找、最后 `$Scoop/buckets/<name>`（main-plus 例外，cwd 优先）。自检发现包内出现字面量 Scoop 路径会失败。
- **规则引擎先于写入**：错误级发现拦住写入，`--force` 可覆盖；`--dry-run` 预览、`--print-json` 输出结果。
- **已有键序保持不变**：`update` 只把*新增*字段插到规范位置，整体重排需显式 `--reorder`。
- **哈希从不凭空捏造**：`--fetch-hash`、`--hash-from-file`，或打印 `bin/checkhashes.ps1` 提示。
- **README 是受控的**：只碰认得的汇总表，其余列逐字节不变；缺少小节时跳过并说明。
- **行尾全局为 CRLF**：完整 `lint` 遍历目录树报告非 CRLF 文本（`W112`，只读），`--fix-format` 只重写 `bucket/*.json` 与 `README.md`。
- **不支持 32bit**：`arch` 只接受 `64bit`、`arm64`、`64bit+arm64`。
- **绝不加 `.json` 数据文件**：bucket CI 会校验仓库里每个变更过的 `.json`，数据一律放进 `.jsonc`。

### Bucket profile 要点

**main-plus** 以 bin 为主（40 个包里 39 个走 `bin`、没有 `shortcuts`），用规范键序，`--flat-url` 折叠单架构块，三列汇总表可带 `language` 列，另有两条规则：E012（`checkver: github` 但 homepage 不是 GitHub 仓库）与 E013（Scoop schema 拒绝的 checkver 字段类型）。

**extras-plus** 以快捷方式为主、README 为英文；唯一的 `⭐️ Summary` 表下有五个 `###` 小节，列为 `App / Auto-Update ? / Note`。lint 基线是零错误级发现，计数实时打印，因为 bucket 随每次 autoupdate 提交增长。

**extras-cn** 面向中文：`中文名称` 排在四列表首，CJK 单元格按显示宽度补齐，分布在 `跨平台` / `Win 专属` / `开源镜像`，另有纯文本镜像表；CJK 描述豁免英文措辞与句号规则。两处上游 bug 修复（`jsonpath` / `xpath` 正则、过度转义的递归删除模式）已提升进共享 core。

## 一致性闸门

旧的 fork 闸门比对三份副本。新闸门校验一个包、三个 profile：必需文件、每个 profile 能否激活、配方数量与 builder 覆盖、规则数（25/23/23）、E012 是否只在 main-plus 启用、文档索引、无 `.json` 守卫，以及两份 README 的包索引。

```bash
python tools/parity_check.py     # 0 = 一致，1 = 有漂移
```

退出码与各 skill 口径一致：`0` 一致，`1` 有漂移。闸门会导入技能库，但不联网、不写 `$Scoop`。

## 维护 skill

```bash
python scoop-manifest/scripts/scoop_manifest.py --bucket extras-plus lint --rules
python scoop-manifest/scripts/scoop_manifest.py --bucket extras-cn upd --all --checkver --apply --rehash
python scoop-manifest/scripts/sm_selftest.py --bucket all
python tools/parity_check.py
```

新增配方：加进 `assets/recipes-common.jsonc` 或对应 bucket 增量，在 `sm_lib` 注册 builder，写进 `references/recipes.md`，然后跑自检。新增规则：同时改 `sm_lib` 与 `references/lint-rules.md`。正文放 `.md`、数据放 `.jsonc`，包内绝不写机器本地路径。

## 目录

| 包                                  | 一句话                              | 设计          |
| :---------------------------------- | :---------------------------------- | :------------ |
| [`scoop-manifest`](#scoop-manifest) | 一个 skill 覆盖三个 bucket manifest | [设计](#设计) |
