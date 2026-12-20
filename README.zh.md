# Scoop-Skills

[English](README.md)

针对 Scoop bucket 的 Agent Skill，它把「上游发了新包」或「上游发了新版本」变成一条命令。

设计原则、实现取舍、算法细节与流程图收在下文的[设计](#设计)一章；两个 skill 本体分别见 [`scoop-create`](#scoop-create) 与 [`scoop-create-np`](#scoop-create-np) 小节。

## 给 Agent 装 skill

仓库提供**两个**自包含包：`scoop-create` 负责便携 bucket，`scoop-create-np` 负责官方
`nonportable` bucket（需要管理员权限）。`scoop-create` 有 `main-plus`、`extras-plus`、
`extras-cn` 三个自定义 profile，以及九个便携官方 profile（`main`、`extras`、`versions`、
`nirsoft`、`sysinternals`、`php`、`nerd-fonts`、`java`、`games` 与通用 `official`）；
`scoop-create-np` 只有 `np` profile（别名 `nonportable`、`np`）。每条命令通过
`--bucket <name>` 选择目标。

| 层级   | 路径                                               | 可用范围     |
| :----- | :------------------------------------------------- | :----------- |
| 用户级 | `~/.workbuddy/skills/scoop-create/`                | 本机所有项目 |
| 用户级 | `~/.workbuddy/skills/scoop-create-np/`             | 本机所有项目 |
| 项目级 | `<project>/.workbuddy/skills/scoop-create/`        | 仅该项目     |
| 项目级 | `<project>/.workbuddy/skills/scoop-create-np/`     | 仅该项目     |

```bash
cp -r scoop-create ~/.workbuddy/skills/scoop-create
cp -r scoop-create-np ~/.workbuddy/skills/scoop-create-np
```

```powershell
# Windows：目录 junction 不需要管理员权限
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\scoop-create" -Target "<repo>\scoop-create"
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\scoop-create-np" -Target "<repo>\scoop-create-np"
```

```bash
# macOS / Linux
ln -s "<repo>/scoop-create" ~/.workbuddy/skills/scoop-create
ln -s "<repo>/scoop-create-np" ~/.workbuddy/skills/scoop-create-np
```

旧的 `scoop-main-plus`、`scoop-extras-plus`、`scoop-extras-cn` 三个包已退役：升级时请同时从仓库和全局 skill 目录移除。

## 调用 skill

触发词对所有 profile 通用：*scoop manifest、generate / update / lint manifest、checkver、autoupdate、hash、version bump、Excavator*，再加上 bucket 名。两个包服务的目标不同，**请求里要点名 bucket**；需要管理员权限的任务交给 `scoop-create-np`。

### scoop-create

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
python scripts/scoop_manifest.py --bucket main gen --name myapp --recipe github-portable-zip --arch 32bit+64bit --url32 <url32> --url64 <url64> --hash32 <sha> --hash64 <sha>
```

### scoop-create-np

```text
给 nonportable 加上新版 Notepad++ 安装包的 manifest，它需要管理员权限。
```

```text
lint 一下 nonportable bucket；安装脚本会用 RunAs 提权。
```

```bash
python scripts/scoop_manifest.py --bucket nonportable lint
python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np --recipe github-exe-installer --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 <url> --installer-script 'if (!(is_admin)) { error "$app requires admin rights" }; Start-Process -FilePath "$dir\setup.exe" -Wait -Verb RunAs' --dry-run
python scripts/scoop_manifest.py --bucket nonportable gen --name myapp-np --recipe github-msi --version 1.2.3 --desc 'My app' --homepage https://example.com --license MIT --url64 'https://example.com/app.msi#/setup.msi_' --msi-mode install --dry-run
python scripts/scoop_manifest.py --bucket nonportable upd --all --checkver --apply --rehash
```

## 设计

一套架构，两包五 profile：配方目录、共享库、三命令 CLI、自检，以及写入前运行的规则引擎。`scoop-create` 有四个 profile（`main-plus`、`extras-plus`、`extras-cn`，以及九个便携官方 bucket 共用的 `official`）；`scoop-create-np` 只有 `np` profile，服务官方 `nonportable` bucket 与需要管理员权限的配方。core 在 `scripts/sm_core.py`；每个 profile 在运行时注入自己的覆盖函数与配方增量。注入后会重绑 `BUILDERS` 与 `LINT_RULES`，使它们指向当前 profile 的函数。

|          | `main-plus`               | `extras-plus`  | `extras-cn`                    |
| :------- | :------------------------ | :------------- | :----------------------------- |
| 规则数   | 25                        | 23             | 23                             |
| 配方数   | 17                        | 15             | 15                             |
| 仓库定位 | cwd 优先，再落到 `$Scoop` | 已安装副本优先 | 已安装副本优先                 |
| README   | 英文，三列                | 英文，五个小节 | 中文，四列含「中文名称」       |
| 描述规则 | 英文                      | 英文           | CJK 描述豁免英文措辞与句号规则 |
| `official`（9 个便携 bucket）| 23                    | 15             | 支持 32bit；README 行可选      |

`scoop-create-np` 的 `np` profile：23 条规则、16 个配方、支持 32bit + 64bit + arm64，默认配方 `github-exe-installer`，`github-msi` 默认 `msi_mode=install`；上游 nonportable README 没有汇总表，因此 README 行同步会跳过。

```mermaid
flowchart TD
    B["--bucket 选择 profile：main-plus / extras-plus / extras-cn / official"] --> S["解析 bucket 根目录：--repo、cwd、$Scoop"]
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
- **架构支持**：九个便携官方 bucket 支持 `32bit`、`64bit`、`arm64` 及 `+` 组合，提供 `--url32` / `--hash32` / `--hash32-from-file`；`main-plus` 按设计拒绝 `32bit`。nonportable 包同样支持三种架构。
- **管理员权限单独剥离**：`scoop-create` 不带提权守卫、`github-exe-installer` 配方或 `msiexec` 安装模式；这些都在 `scoop-create-np` 中，与 `nonportable` bucket 一起提供，`is_admin` 与 `-Verb RunAs` 在该包内是预期写法，不会被当作危险模式。
- **绝不加 `.json` 数据文件**：bucket CI 会校验仓库里每个变更过的 `.json`，数据一律放进 `.jsonc`。

### Bucket profile 要点

**main-plus** 以 bin 为主（40 个包里 39 个走 `bin`、没有 `shortcuts`），用规范键序，`--flat-url` 折叠单架构块，三列汇总表可带 `language` 列，另有两条规则：E012（`checkver: github` 但 homepage 不是 GitHub 仓库）与 E013（Scoop schema 拒绝的 checkver 字段类型）。

**extras-plus** 以快捷方式为主、README 为英文；唯一的 `⭐️ Summary` 表下有五个 `###` 小节，列为 `App / Auto-Update ? / Note`。lint 基线是零错误级发现，计数实时打印，因为 bucket 随每次 autoupdate 提交增长。

**extras-cn** 面向中文：`中文名称` 排在四列表首，CJK 单元格按显示宽度补齐，分布在 `跨平台` / `Win 专属` / `开源镜像`，另有纯文本镜像表；CJK 描述豁免英文措辞与句号规则。两处上游 bug 修复（`jsonpath` / `xpath` 正则、过度转义的递归删除模式）已提升进共享 core。

**official** 服务九个便携官方 bucket：`main`、`extras`、`versions`、`nirsoft`、`sysinternals`、`php`、`nerd-fonts`、`java`、`games`。它沿用共享的 23 条规则，新增 `url32` / `hash32`，并允许 32bit-only 或 32bit+arm64 架构块。这些 bucket 的 README 格式各异：只有 `--section` 指向可识别的汇总表时才写行，否则跳过并说明原因。

**np**（`scoop-create-np`）服务官方 `nonportable` bucket。它新增默认配方 `github-exe-installer` 与 `github-msi` 的 `msi_mode=install` 路径（`is_admin` 守卫 + `Start-Process msiexec ... -Verb RunAs`），保留 32bit 支持，并因为上游 README 没有汇总表而跳过 README 行同步。便携包 `scoop-create` 拒绝把 `nonportable` 当作 bucket。

## 一致性闸门

闸门校验两个包（共五个 profile）：必需文件、每个 profile 与 bucket 别名能否激活、配方数量与 builder 覆盖、规则数（`scoop-create` 为 25/23/23/23，`np` 为 23）、E012 是否只在 main-plus 启用、提权 builder 是否只在 `scoop-create-np` 存在、文档索引、无 `.json` 守卫，以及两份 README 是否索引两个包。

```bash
python tools/parity_check.py     # 0 = 一致，1 = 有漂移
```

退出码与各 skill 口径一致：`0` 一致，`1` 有漂移。闸门会导入技能库，但不联网、不写 `$Scoop`。

## 维护 skill

```bash
python scoop-create/scripts/scoop_manifest.py --bucket extras-plus lint --rules
python scoop-create/scripts/scoop_manifest.py --bucket extras-cn upd --all --checkver --apply --rehash
python scoop-create/scripts/sm_selftest.py --bucket all
python scoop-create-np/scripts/sm_selftest.py --bucket all
python tools/parity_check.py
python tools/tokencheck.py       # SKILL.md token / 行数预算
```

新增配方：加进 `assets/recipes-common.jsonc` 或对应 profile 增量，在 `sm_core.py` 注册 builder，写进 `references/recipes.md`，然后跑自检。新增规则：同时改 `sm_core.py` 与 `references/lint-rules.md`。正文放 `.md`、数据放 `.jsonc`，两个包内都绝不写机器本地路径。

skill 写作基础见 [`docs/basics.md`](docs/basics.md)（边界、触发、步骤、编排、篇幅预算）；`tools/tokencheck.py` 落实 5000 token / 500 行软预算并检查结尾的 `篇幅说明`。
