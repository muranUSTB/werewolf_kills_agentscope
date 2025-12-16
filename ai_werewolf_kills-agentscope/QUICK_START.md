# 快速开始指南

## 5 分钟快速上手

### 第 1 步: 配置 API (1 分钟)

编辑 `env.json`:

```json
{
    "api_key": "your-api-key",
    "base_url": "https://api.siliconflow.cn/v1",
    "model": ["deepseek-ai/DeepSeek-V3.1-Terminus"] * 8
}
```

### 第 2 步: 测试 API (1 分钟)

```bash
cd werewolf_agentscope
python test_api.py
```

预期输出:
```
✓ API 调用成功
响应: ChatResponse(...)
```

### 第 3 步: 运行游戏 (3 分钟)

```bash
python run_game.py
```

选择策略计划 (按 Enter 使用默认):
```
选择策略计划 (默认 default): 
```

游戏开始!

## 常用命令

| 命令 | 说明 |
|------|------|
| `python test_setup.py` | 测试框架设置 |
| `python test_api.py` | 测试 API 连接 |
| `python run_game.py` | 运行游戏 (推荐) |
| `python main.py` | 运行游戏 (完整版) |

## 修改提示词

编辑 `prompts.py`:

```python
# 修改村民的提示词
RolePrompts.VILLAGER = {
    "role_name": "村民",
    "role_instruction": "你是普通村民...",
    "suggestion": "你可以大胆发言",
}

# 修改游戏提示词
GamePrompts.NIGHT_BEGIN = "天黑请闭眼"

# 添加新策略
PlanStrategies.CUSTOM = {
    "name": "custom",
    "villager": "你的自定义提示词",
    # ...
}
```

## 文件说明

| 文件 | 说明 |
|------|------|
| `prompts.py` | 所有提示词定义 |
| `agents.py` | Agent 类定义 |
| `game.py` | 游戏逻辑 |
| `game_state.py` | 游戏状态管理 |
| `main.py` | 命令行入口 |
| `run_game.py` | 简化运行脚本 |

## 常见问题

### Q: API 返回 "Not Found"

A: 检查 `env.json` 中的 `base_url` 是否为 `https://api.siliconflow.cn/v1`

### Q: 游戏运行很慢

A: 在 `run_game.py` 中修改 `stream=False` 和 `max_rounds=5`

### Q: 如何修改游戏规则

A: 编辑 `game.py` 中的游戏逻辑

### Q: 如何添加新角色

A: 
1. 在 `prompts.py` 中添加角色提示词
2. 在 `game.py` 中添加角色逻辑
3. 在 `game_state.py` 中添加角色管理

## 下一步

- 📖 阅读 `AGENTSCOPE_MIGRATION.md` 了解详细信息
- 🔧 修改 `prompts.py` 自定义提示词
- 🎮 运行 `python run_game.py` 开始游戏
- 🌐 查看 `game_engine.py` 了解 WebUI 集成

## 支持

遇到问题? 检查:
1. `env.json` 配置是否正确
2. `python test_api.py` 是否通过
3. `AGENTSCOPE_MIGRATION.md` 中的常见问题

---

祝你使用愉快! 🎮
