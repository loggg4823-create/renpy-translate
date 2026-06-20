# Ren'Py Translation Toolkit

Ren'Py 视觉小说游戏汉化/翻译工具包。包含 Claude Code skill 指令和 Python 脚本，支持将 Ren'Py 游戏翻译成中文（或其他语言）。

## 功能特点

- **项目分析** — 自动检测游戏类型（奇幻/科幻/现代/恐怖等）、翻译模式（`strings:` 或 `dialogue:`）
- **文本提取** — 从 `.rpy` 源文件中提取旁白和对话文本
- **AI 翻译** — 支持 DeepSeek / OpenAI / Anthropic (Claude) API，含断点续传
- **翻译文件生成** — 自动生成符合 Ren'Py 翻译架构的 `.rpy` 翻译文件
- **验证去重** — 检查跨文件重复、反转文本标签，清理 `.rpyc` 缓存
- **一键流水线** — 全自动执行分析→提取→翻译→生成→验证

## 快速开始

```bash
# 1. 分析项目
python scripts/renpy_translate.py analyze game/ --language zh

# 2. 提取文本
python scripts/renpy_translate.py extract game/

# 3. 翻译（确保已设置 API Key）
export DEEPSEEK_API_KEY="sk-xxxx"
python scripts/renpy_translate.py translate game/

# 4. 生成翻译文件
python scripts/renpy_translate.py generate game/

# 5. 验证
python scripts/renpy_translate.py verify game/

# 或一键执行
python scripts/renpy_translate.py pipeline game/ --language zh
```

所有命令需在 Ren'Py 项目根目录下运行。

## 安装为 Claude Code Skill

将本仓库 clone 到 Claude Code 的 skills 目录：

```bash
git clone https://github.com/loggg4823-create/renpy-translate.git \
  ~/.claude/skills/renpy-translate
```

然后在 Claude Code 中输入：
- "把这个 Ren'Py 游戏翻译成中文"
- "translate this Ren'Py visual novel"

## 配置

在游戏目录下的 `translation_config.json` 中配置：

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

支持的 provider: `deepseek`, `openai`, `anthropic`

## 项目结构

```
renpy-translate/
├── SKILL.md                    # Claude Code skill 指令（翻译本地化规范、工作流）
├── scripts/
│   └── renpy_translate.py      # Python 工具包（核心翻译引擎）
├── evals/
│   └── evals.json              # Claude Code 测试用例
├── references/
│   └── 问题分析与经验总结.md     # 开发过程中的踩坑记录
├── README.md
├── LICENSE
└── .gitignore
```

## 许可证

MIT
