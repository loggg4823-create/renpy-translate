---
name: renpy-translate
description: >-
  Translate Ren'Py visual novel games to Chinese or other languages. Detects
  custom say screens that use renpy.translate_string() (critical for correct
  translation section placement), extracts narrator texts from source .rpy
  files, generates translations via API (DeepSeek/OpenAI/Claude), and creates
  properly structured translation files. Use for ANY Ren'Py translation task
  including "翻译这个游戏", "给这个Ren'Py游戏做汉化", "translate this Ren'Py
  game", "make Chinese translation for this visual novel".
risk: low
source: custom
date_added: "2026-06-19"
---

# Ren'Py 游戏翻译 Skill

指导 Claude Code 将 Ren'Py 视觉小说游戏翻译成中文（或其他语言）。

---

## 翻译本地化规范

> 遵循以下规范可以减少机翻感，产出更自然、更有灵魂的译文。

### 1. 专有名词统一

| 规则 | 说明 |
|------|------|
| **首次确定后全篇统一** | 角色名、技能名、地名在第一次翻译时确定译法，之后所有文件保持一致 |
| **维护术语表** | 在 `translation_config.json` 的 `terms` 字段中记录已确定的术语翻译 |
| **同名同译** | 同一个英文/日文名称在不同语境下必须用同一个中文译名 |

```json
{
  "terms": {
    "Adelaide": "阿德莱德",
    "Mana": "魔力",
    "Fireball": "火球术",
    "Elfheim": "精灵之森"
  }
}
```

### 2. 角色个性化翻译

每个角色的台词要符合其性格设定，翻译前先识别角色性格标签：

| 性格类型 | 翻译策略 | 示例 |
|----------|----------|------|
| **傲娇** | 保留口是心非的语气，用"谁、谁要……！"句式 | "Hmph! It's not like I wanted to help you!" → "哼！谁、谁要帮你啊！" |
| **莽夫/直爽** | 用词简洁直接，少修饰 | "I'll smash your face in!" → "少废话，干就完了！" |
| **温柔/治愈** | 多用敬语，语气柔和 | "Are you okay? Please don't push yourself." → "你没事吧？不要太勉强自己哦。" |
| **冷傲/寡言** | 句子简短，不带语气词 | "I see. Let's go." → "知道了。走吧。" |
| **年长/长辈** | 措辞稳重，适当使用"罢了""如此"等 | "That's how things are sometimes, my boy." → "世间之事，有时便是如此啊，孩子。" |
| **萝莉/正太** | 语气活泼，带儿化音或叠词 | "Look look! It's so sparkly!" → "快看快看！好闪闪发亮呀！" |
| **反派/狂妄** | 嚣张跋扈，多用"本大爷""杂碎"等 | "You dare stand before me? How amusing." → "竟敢站在本大爷面前？可笑至极。" |

### 3. 战斗与系统术语

| 类别 | 处理方式 |
|------|----------|
| **通用缩写** | HP/MP/ATK/DEF/SPD/EXP/LV — **保留不译** |
| **技能名** | 需要本地化，使用符合世界观的中文命名（Fireball→火球术，Heal→治愈术） |
| **物品/装备** | 本地化（Iron Sword→铁剑、Health Potion→生命药水） |
| **种族/职业** | 约定俗成的译法（Elf→精灵、Dwarf→矮人、Orc→兽人、Paladin→圣骑士） |
| **状态效果** | 常见游戏译名（Poison→中毒、Stun→眩晕、Silence→沉默、Berserk→狂暴） |

### 4. 语气词本地化

**日文 => 中文：**

| 日文 | 中文 | 语境 |
|------|------|------|
| えっと | 那个…… | 犹豫/思考时 |
| うーん | 嗯…… | 思考/犹豫 |
| あの…… | 请问……/那个…… | 搭话/犹豫 |
| わあ！ | 哇！ | 惊喜 |
| ええっ！？ | 哎？！/不会吧！？ | 惊讶/难以置信 |
| ふふ | 呵呵 | 轻笑(友好或腹黑) |
| はあ…… | 唉…… | 叹息 |
| もう！ | 真是的！ | 抱怨/撒娇 |
| ねえ | 喂/我说啊 | 引起注意 |
| えへへ | 诶嘿嘿 | 不好意思/得意 |

**英文 => 中文：**

| 英文 | 中文 |
|------|------|
| Well... | 那个……/嗯…… |
| Uh.../Um... | 呃…… |
| Ah! | 啊！ |
| Hmm... | 嗯…… |
| Oh my | 哎呀 |
| Geez/Jeez | 真是的 |
| Huh? | 咦？/嗯？ |
| Ugh... | 呃啊…… |
| Whoa! | 喔！/哇哦！ |
| Phew... | 呼……(松口气) |
| Hey! | 喂！/喂喂！ |
| Aww... | 啊……(失望)/哎呀…… |

### 5. 文化梗处理

| 情况 | 处理方式 | 示例 |
|------|----------|------|
| 日本特有文化概念 | 保留原词，用（）加注 | お祭り → 祭典（日本的传统庙会活动） |
| 英文双关语 | 尽量找中文等效表达 | "Time flies like an arrow; fruit flies like a banana." → 另找中文双关或（）注明 |
| 食物/物品名 | 视受众决定是否本地化 | おでん→关东煮、たこ焼き→章鱼烧(不需加注) |
| 谚语/俗语 | 找中文对应谚语 | "The early bird catches the worm" → 早起的鸟儿有虫吃 |
| 特定文化梗 | （）中注明文化背景 | "He's like a salaryman..." → "他简直像个上班族……（日本特有的公司职员文化）" |

**核心原则：让译文读起来像原文就是写给中文读者的，而不是翻译的。** 但对理解原文语境有必要的文化信息，用（）提供轻量注释。

---

## 游戏类型分析与针对性翻译

### 为什么需要分析游戏类型

许多英文单词在不同游戏类型中有完全不同的含义。例如：

| 单词 | 奇幻 RPG 中的译法 | 科幻中的译法 | 现代题材中的译法 |
|------|-------------------|-------------|-----------------|
| **mage** | 魔法师 | _(不出现)_ | _(不出现)_ |
| **guard** | 守卫 | 卫兵/护卫机器人 | 保安/警卫 |
| **dragon** | 龙 | 龙王级战舰(代号) | _(不出现)_ |
| **party** | 队伍/同伴 | 小队 | 派对/聚会 |
| **spirit** | 灵魂/精灵 | 意识体 | 精神/心态 |

### 游戏类型检测策略

`analyze` 命令自动扫描源文件判断游戏类型：

| 游戏类型 | 高频关键词 | 翻译策略 |
|----------|-----------|----------|
| **奇幻 RPG** | magic, sword, dragon, knight, elf, scroll, dungeon | 武侠/奇幻风格术语，技能名用"术""咒""诀" |
| **科幻** | spaceship, alien, cyber, AI, robot, galaxy | 科技感词汇，专业术语准确，语气偏冷峻 |
| **现代日常** | school, office, apartment, phone, train | 口语化，贴近现代生活用语，不必过度修饰 |
| **历史题材** | king, castle, lord, medieval, throne | 半文言风格，使用"阁下""陛下""臣"等称谓 |
| **恐怖** | dark, shadow, monster, fear, blood | 营造氛围感，用词偏阴暗，句式可适当破碎化 |
| **恋爱模拟** | love, date, romance, heart, kiss | 情感表达细腻，严格符合角色性格，保留暧昧感 |
| **喜剧/恶搞** | funny, silly, joke, parody, lol | 灵活处理，可适当玩梗，语气夸张 |
| **悬疑/推理** | detective, mystery, clue, murder, investigate | 逻辑清晰，保留关键线索的精确表述 |

### 整合到工作流

在 `analyze` 阶段自动检测游戏类型，将结果存入 `translation_config.json`：

```json
{
  "game_genre": "fantasy_rpg",
  "game_genre_label": "奇幻 RPG",
  "game_vibe": "serious"
}
```

翻译 prompt 会自动注入游戏类型上下文，让 API 产生的译文更贴合世界观。

---

## 重要：Ren'Py 翻译架构知识

> **不理解这个区别会导致翻译不生效。** 之前修复 PMC Promiscuity 时反复失败，根源就在这里。

Ren'Py 有两种翻译节类型，**机制完全不同**：

| 节类型 | 解析方式 | 查找机制 | 适用场景 |
|--------|----------|----------|----------|
| `translate zh strings:` | `translate_strings()` → `TranslateString` 节点 → 注册到翻译字典 | `renpy.translate_string()` 直接查字典 | 自定义 say screen 文本、角色对话、旁白 |
| `translate zh dialogue:` | `parse_block()` → 把 `old` 解析为**角色名** Say 语句 | `Translate.lookup()` 运行时匹配 | 仅标准 Ren'Py say 行为 |

### 最关键的一条规则

**如果游戏的 `screens.rpy` 中有 `renpy.translate_string()` 调用，所有翻译必须放在 `translate zh strings:` 节。**

```renpy
# screens.rpy — 自定义 say screen
screen say(who, what):
    $ what = renpy.translate_string(what)  # ← 有这行！
```

这种情况下，`translate zh dialogue:` 节中的 old/new 对**永远不会被读取**，因为 `renpy.translate_string()` 只查 strings 节。

另外，`old` 在 `dialogue:` 节中被 `say_statement()` 解析为角色名（不是有效的翻译条目），这是 Ren'Py 解析器的硬编码行为。

### 其他必须知道的问题

| 问题 | 原因 | 解决 |
|------|------|------|
| 翻译重复错误 | 同一个文本出现在多个源文件中，每个文件都加了一组 old/new | 必须去重（跨文件 + 文件内） |
| 修改不生效 | Ren'Py 缓存了 `.rpyc` 文件 | 必须删除 `.rpyc` 缓存 |
| Windows 中文路径 | `os.path.realpath()` 对中文路径乱码 | 始终用相对路径（在项目目录运行脚本） |
| 文件写入不持久化 | 同一进程连续读写文件有缓存问题 | 每步用独立 Python 进程 |

## 工作流程

```
┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│  analyze  │──▶│ extract  │──▶│ translate│──▶│ generate │──▶│  verify  │
│ 项目分析  │   │ 文本提取  │   │ 翻译生成  │   │ 文件生成  │   │ 验证去重  │
└──────────┘   └──────────┘   └──────────┘   └──────────┘   └──────────┘
```

### 第一步：分析项目

```bash
cd <游戏项目目录>
python scripts/renpy_translate.py analyze game/ --language zh
```

执行内容：
- 扫描 `game/` 目录下的 `.rpy` 文件
- 检测 `screens.rpy` 中是否有 `renpy.translate_string()`
- 生成 `translation_config.json`

### 第二步：提取文本

```bash
python scripts/renpy_translate.py extract game/
```

执行内容：
- 从源文件中提取旁白文本（独立 `"text"` 行，排除 `$`、`define`、`default` 等）
- 支持自定义对话模式（通过配置文件中的 `custom_dialogue_patterns`）
- 输出到 `game/tl/narrator_export.json`

### 第三步：翻译

先确保环境变量中设置了 API Key：

```bash
# DeepSeek (推荐)
export DEEPSEEK_API_KEY="sk-xxxx"
python scripts/renpy_translate.py translate game/
```

执行内容：
- 调用 API 批量翻译，支持断点续传
- 进度保存到 `game/tl/narrator_translations.json`

### 第四步：生成翻译文件

```bash
python scripts/renpy_translate.py generate game/
```

执行内容：
- 根据 `say_mode` 判断，将翻译放入正确的节类型
- **安全策略**：默认全部放入 `strings:` 节
- 如果已有翻译文件，会移除非法的 dialogue 节内容

### 第五步：验证

```bash
python scripts/renpy_translate.py verify game/
```

执行内容：
- 统计每个文件的 strings/dialogue 节条目数
- 检查跨文件重复
- **检测反转的 Ren'Py 文本标签**（如 `{/b}` 当 `{b}` 用）
- 自动删除 `.rpyc` 缓存

如果检测到反转标签，运行：
```bash
python scripts/renpy_translate.py verify game/ --fix-tags
```

> **为什么需要检查文本标签？** AI 模型经常把 Ren'Py 的 `{b}`（开标签）和 `{/b}`（闭标签）搞反，因为 HTML 中 `</b>` 才是闭标签。反转的标签会导致游戏运行时 `'/b' closes a text tag that isn't open` 崩溃。

### 一键执行

```bash
python scripts/renpy_translate.py pipeline game/ --language zh
```

> **注意**：`pipeline` 命令在同一个进程中执行所有步骤。如果遇到写入不持久化问题，请拆分为独立命令分别执行。

## API 配置

在 `translation_config.json` 中配置 API（`analyze` 命令会自动创建默认配置）：

```json
{
  "api": {
    "provider": "deepseek",
    "base_url": "https://api.deepseek.com/anthropic",
    "api_key_env": "DEEPSEEK_API_KEY",
    "model": "deepseek-chat",
    "batch_size": 50
  }
}
```

支持的 provider: `deepseek`、`openai`、`anthropic`

### 自定义对话模式

如果游戏使用了自定义对话函数（如 `call AdelaideSays("text", sprite, side)`），在配置中添加：

```json
{
  "custom_dialogue_patterns": [
    {
      "regex": "call AdelaideSays\\(\"([^\"]+)\"",
      "group": 1,
      "description": "AdelaideSays dialogue calls"
    }
  ]
}
```

## 常见错误处理

### 错误："A translation for '...' already exists"

**原因**：同一条文本出现在多个源文件中，生成翻译时重复添加。

**解决**：
1. 运行 `python scripts/renpy_translate.py verify game/` 查看重复
2. 编辑 `.rpy` 翻译文件，删除重复的 old/new 对
3. 删除 `.rpyc` 缓存，重新启动游戏

### 错误：修改后翻译不生效

**原因**：Ren'Py 缓存了 `.rpyc` 文件。

**解决**：删除 `game/tl/zh/` 目录下所有 `.rpyc` 文件。

### 错误："Translation nodes cannot be run directly"

**原因**：`translate zh dialogue:` 节中的内容被直接执行。

**解决**：不要用 `dialogue:` 节存放 old/new 对，改用 `strings:` 节。

## 工具包

`renpy_translate.py` 是本 skill 附带的 Python 工具包，位于 `scripts/renpy_translate.py`。

所有命令都需要在 Ren'Py 项目根目录下运行（`game/` 目录所在位置）。

生成的配置文件和翻译数据都保存在 `game/tl/` 目录下：

```
game/tl/
├── {lang}/                  # 翻译 .rpy 文件
│   ├── script.rpy
│   └── ...
├── narrator_export.json     # 提取的旁白文本
└── narrator_translations.json  # 翻译映射表
```

## 不适用场景

本 skill 不处理以下情况：
- 需要修改 Ren'Py 引擎源码的翻译问题
- 非 `.rpy` 格式的文本资源（如 JavaScript、JSON 配置等）
- 图片/Spine 动画中的 embedded 文本
