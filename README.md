# AI狼人杀 (基于AgentScope框架)

[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![AgentScope](https://img.shields.io/badge/AgentScope-Framework-green.svg)](https://github.com/modelscope/agentscope)

一个基于[AgentScope](https://github.com/modelscope/agentscope)框架开发的多智能体AI狼人杀游戏，支持12名玩家AI角色扮演，包含完整的狼人杀规则和智能对话系统。

## ✨ 特性

- 🎮 **完整游戏体验**: 支持12人标准局（4村民+预言家+女巫+守卫+猎人+3狼人+狼王）
- 🤖 **多智能体架构**: 基于AgentScope框架，每个角色都是独立的AI智能体
- 💬 **智能对话系统**: 基于大语言模型的自然语言交互
- 🔄 **异步处理**: 支持并发对话和状态管理
- 🏗️ **模块化设计**: 清晰的角色、提示词和游戏逻辑分离
- 🎯 **策略多样化**: 6种预设策略模式可选
- 🌐 **WebUI支持**: 可视化游戏界面（可选）
- 📝 **游戏日志**: 自动保存完整游戏记录到logs目录
- 🛡️ **信息隔离**: 严格的角色信息隔离机制
- 🤝 **狼人讨论**: 支持狼人团队内部讨论和投票决策

## 📦 项目结构
webui:未完成的前端相关，欢迎扩展
agentscope：框架源码直接调用本地
logs：日志文件

项目主体：
```
werewolf_agentscope/
├── __init__.py              # 包初始化
├── agents.py                # Agent定义（基于AgentScope）
├── models.py                # Pydantic结构化输出模型
├── prompts.py               # 角色提示词和策略
├── game_state.py            # 游戏状态管理
├── game.py                  # 核心游戏逻辑
├── game_engine.py           # WebUI引擎集成
├── main.py                  # 命令行入口
├── run_game.py              # 快速运行脚本
├── test_setup.py            # 环境测试工具
└── logs/                    # 游戏日志目录
```

## 🚀 快速开始

### 1. 环境准备

确保你的Python版本 >= 3.9

```bash
# 克隆项目
git clone https://github.com/yourusername/ai_werewolf_agentscope.git
cd ai_werewolf_agentscope

# 安装依赖（如果需要）
pip install agentscope
```

### 2. 配置API

编辑 `env.json` 文件，配置你的大语言模型API：

```json
{
    "api_key": "your-api-key-here",
    "base_url": "https://api.siliconflow.cn/v1",
    "model": ["deepseek-ai/DeepSeek-V3.1-Terminus"] * 12
}
```

支持的模型提供商：

- OpenAI
- Anthropic
- 智谱AI
- DeepSeek
- SiliconFlow
- 其他兼容OpenAI API的提供商

### 3. 运行游戏

```bash
cd werewolf_agentscope

# 方法1: 快速运行（推荐）
python run_game.py

# 方法2: 完整版
python main.py
```

### 4. 测试环境

```bash
# 测试API连接
python test_api.py

# 测试框架设置
python test_setup.py
```

## 🎯 游戏角色

本游戏支持12人标准局，包含以下角色：

| 阵营 | 角色   | 数量 | 技能描述                           |
| ---- | ------ | ---- | ---------------------------------- |
| 好人 | 村民   | 4    | 无特殊技能，通过发言和投票找出狼人 |
| 好人 | 预言家 | 1    | 每晚查验一名玩家身份               |
| 好人 | 女巫   | 1    | 拥有解药和毒药各一瓶               |
| 好人 | 守卫   | 1    | 每晚守护一名玩家                   |
| 好人 | 猎人   | 1    | 被投票或击杀时可开枪带走一人       |
| 狼人 | 狼人   | 3    | 每晚参与击杀行动                   |
| 狼人 | 狼王   | 1    | 被票出局或被毒死时可开枪带走一人   |

## 🧠 策略模式

游戏提供6种预设策略模式：

- **default**: 自由发挥模式，AI自主决策
- **complicated**: 深度思考模式，复杂推理
- **simple**: 简化发言模式，简洁明了
- **cautious**: 谨慎发言模式，小心翼翼
- **bold**: 大胆发言模式，积极主动
- **crazy**: 混淆视听模式，迷惑对手

## 🔧 代码示例

### 基本使用

```python
import asyncio
from werewolf_agentscope.game import WerewolfGame
from werewolf_agentscope.agents import WerewolfPlayerAgent
from agentscope.model import OpenAIChatModel

# 创建模型
model = OpenAIChatModel(
    model_name="gpt-4",
    api_key="your-api-key",
    base_url="https://api.openai.com/v1"
)

# 创建12名玩家
roles = [
    "villager", "villager", "villager", "villager",
    "prophet", "witch", "guard", "hunter",
    "wolf", "wolf", "wolf", "wolf_king"
]

players = [
    WerewolfPlayerAgent(
        name=f"玩家{i+1}",
        role=role,
        number=i+1,
        model=model,
    )
    for i, role in enumerate(roles)
]

# 运行游戏
game = WerewolfGame(players)
result = asyncio.run(game.run())

print(f"游戏结束，胜利方: {result.winner}")
```

### 自定义策略

```python
from werewolf_agentscope.prompts import PlanStrategies

# 添加自定义策略
PlanStrategies.MY_CUSTOM = {
    "name": "my_custom",
    "villager": "作为村民，你应该仔细分析每个人的发言...",
    "wolf": "作为狼人，你需要伪装自己并配合队友...",
    # 其他角色...
}
```

## 🏗️ AgentScope框架特性

本项目充分利用AgentScope框架的以下特性：

1. **AgentBase基类**: 所有角色继承自 `AgentBase`，提供统一的智能体接口
2. **异步消息机制**: 支持多智能体间的异步通信
3. **MsgHub消息中心**: 实现广播和私聊功能，支持狼人团队讨论
4. **结构化输出**: 使用Pydantic模型确保输出格式规范
5. **状态管理**: 内置的游戏状态持久化机制
6. **模型抽象层**: 支持多种大语言模型后端

## 📝 游戏日志

每次游戏都会自动保存完整的游戏日志到 `logs` 目录下。

### 日志文件位置

```
logs/
├── game_20251130_143025.log
├── game_20251130_145312.log
└── ...
```

### 日志文件命名

格式: `game_YYYYMMDD_HHMMSS.log`

- `YYYYMMDD`: 年月日
- `HHMMSS`: 时分秒

### 日志内容示例

```
==================================================
游戏开始时间: 2025-11-30 14:30:25
==================================================

玩家配置:
  1号 - 村民 (好人)
  2号 - 狼人 (狼人)
  3号 - 预言家 (好人)
  ...

==================================================
第 1 夜
==================================================
[守卫] 守护 3 号玩家
[狼人] 最终选择刀 5 号玩家
[女巫] 使用解药救了 5 号玩家
[预言家] 查验 2 号玩家，是坏人

==================================================
第 1 天
==================================================
  5号玩家死亡 (村民, 死因: 狼人击杀)

==================================================
游戏结束
==================================================
胜利方: 好人阵营
```

### 查看日志

```bash
# Windows
type logs\game_20251130_143025.log

# Linux/Mac
cat logs/game_20251130_143025.log
```

## 🛠️ 核心修复与改进

### 1. 守卫女巫同时作用规则

**问题**: 守卫守护和女巫救人同时作用在狼人刀的目标上时，目标应该死亡（根据原规则），但实际游戏中没有死。

**原规则**: "假如守卫和女巫同时守/救狼人刀的对象，目标仍旧死亡"

**死亡判定表**:

| 狼人刀 | 守卫守 | 女巫救 | 结果 | 说明               |
| ------ | ------ | ------ | ---- | ------------------ |
| 是     | 是     | 是     | 死亡 | 守卫和女巫同时作用 |
| 是     | 是     | 否     | 不死 | 守卫守护但女巫没救 |
| 是     | 否     | 是     | 不死 | 女巫救但守卫没守   |
| 是     | 否     | 否     | 死亡 | 都没保护           |

**修复位置**: `game.py` 中的 `_resolve_night_deaths()` 方法

### 2. 狼人讨论机制

**问题**: 狼人晚上刀人应该讨论出结果，而不是各自思考最后一个人敲定。

**改进方案**: 使用 AgentScope 的 `MsgHub` 让狼人进行实时对话讨论。

**讨论流程**:

#### 讨论阶段 (3轮)

- 创建狼人讨论 MsgHub
- 启用自动广播 (`enable_auto_broadcast=True`)
- 狼人轮流发表意见
- 狼人可以基于其他狼人的意见调整策略

#### 投票阶段

- 关闭自动广播 (`set_auto_broadcast(False)`)
- 每个狼人独立投票
- 统计投票结果

#### 平票处理

- 如果投票平票，随机选一个狼人重新选择
- 该狼人知道其他狼人的投票结果后重新决策

**关键特性**:

- ✓ 狼人可以相互讨论和协商
- ✓ 讨论内容只有狼人能看到（信息隔离）
- ✓ 讨论后进行民主投票
- ✓ 平票时有明确的处理机制

**代码示例**:

```python
async with MsgHub(
    participants=wolves,
    enable_auto_broadcast=True,
    announcement=await self.moderator.announce(
        "狼人请睁眼，你们可以讨论今晚要刀谁。"
    ),
    name="wolves_discussion",
) as wolves_hub:
    # 讨论阶段
    for i in range(3):
        for wolf in wolves:
            reply = await wolf.reply()
  
    # 投票阶段
    wolves_hub.set_auto_broadcast(False)
    # ... 投票逻辑
```

### 3. 信息隔离机制

#### 公开信息（所有玩家都能看到）

- 天亮/天黑
- 死亡公告
- 发言和投票

#### 私密信息（只有特定玩家能看到）

- 角色身份
- 预言家查验结果
- 女巫行动提示

#### 讨论信息（只有讨论参与者能看到）

- 狼人讨论内容
- 狼人投票结果

## 📚 开发指南

### 添加新角色

1. 在 `prompts.py`中定义角色提示词
2. 在 `game_state.py`中添加角色管理
3. 在 `game.py`中实现角色逻辑
4. 更新玩家创建逻辑

### 修改游戏规则

编辑 `game.py`中的相关方法，例如：

- `night_phase()`: 修改夜晚阶段流程
- `day_phase()`: 修改白天阶段流程
- `voting_phase()`: 修改投票机制

### 自定义提示词

编辑 `prompts.py`中的 `RolePrompts`和 `GamePrompts`类来自定义AI行为。

## 📖 文档

- [快速开始指南](QUICK_START.md)
- [AgentScope官方文档](https://agentscope.readthedocs.io/)

## 🤝 贡献

欢迎提交Issue和Pull Request！

1. Fork本项目
2. 创建你的特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交你的修改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 开启一个Pull Request

## 📄 许可证

本项目采用 MIT 许可证 - 查看 [LICENSE](LICENSE) 文件了解详情

## 🙏 致谢

- [AgentScope](https://github.com/modelscope/agentscope) - 强大的多智能体框架
- 所有为大语言模型和多智能体系统贡献的开发者们
- 项目(https://github.com/daishuge/ai_werewolf)的一些思路和基础提示词

---

**注意**: 请确保在使用前配置好你的API密钥，并遵守相关服务提供商的使用条款。
