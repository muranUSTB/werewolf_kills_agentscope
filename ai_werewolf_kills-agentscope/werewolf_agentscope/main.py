# -*- coding: utf-8 -*-
"""狼人杀游戏入口"""
import asyncio
import json
import random
import sys
from pathlib import Path

# 添加 agentscope 到路径
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "agentscope" / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "agentscope" / "src"))
if str(REPO_ROOT / "werewolf_agentscope") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "werewolf_agentscope"))

from agentscope.model import OpenAIChatModel

from agents import WerewolfPlayerAgent
from game import WerewolfGame
from prompts import PlanStrategies


def load_config() -> dict:
    """加载配置"""
    config_path = REPO_ROOT / "env.json"
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    
    # 默认配置
    return {
        "api_key": "",
        "base_url": "https://openrouter.ai/api/v1",
        "model": ["x-ai/grok-4-fast"] * 8,
    }


def create_model(api_key: str, base_url: str, model_name: str) -> OpenAIChatModel:
    """创建语言模型"""
    print(f"  创建模型: {model_name}")
    print(f"  API 端点: {base_url}")
    return OpenAIChatModel(
        model_name=model_name,
        api_key=api_key,
        stream=True,
        client_args={"base_url": base_url},
    )


def create_players(
    config: dict,
    plan_name: str = "default",
) -> list[WerewolfPlayerAgent]:
    """创建玩家
    
    Args:
        config: 配置字典
        plan_name: 策略计划名称
    
    Returns:
        12个玩家 Agent 列表
    """
    api_key = config.get("api_key", "")
    base_url = config.get("base_url", "https://openrouter.ai/api/v1")
    model_list = config.get("model", ["x-ai/grok-4-fast"] * 12)
    
    # 获取策略计划
    plan = PlanStrategies.get_plan_by_name(plan_name)
    
    # 角色配置 (12人)
    roles = [
        ("villager", plan.get("villager", "自由发挥")),
        ("villager", plan.get("villager", "自由发挥")),
        ("villager", plan.get("villager", "自由发挥")),
        ("villager", plan.get("villager", "自由发挥")),
        ("prophet", plan.get("prophet", "自由发挥")),
        ("witch", plan.get("witch", "自由发挥")),
        ("wolf", plan.get("wolf", "自由发挥")),
        ("wolf", plan.get("wolf", "自由发挥")),
        ("wolf", plan.get("wolf", "自由发挥")),
        ("wolf_king", plan.get("wolf_king", "自由发挥")),
        ("guard", plan.get("guard", "自由发挥")),
        ("hunter", plan.get("hunter", "自由发挥")),
    ]
    
    # 随机分配座位号和模型
    random.shuffle(roles)
    random.shuffle(model_list)
    
    players = []
    for i, ((role, role_plan), model_name) in enumerate(zip(roles, model_list), 1):
        model = create_model(api_key, base_url, model_name)
        player = WerewolfPlayerAgent(
            name=f"玩家{i}",
            role=role,
            number=i,
            model=model,
            plan=role_plan,
        )
        players.append(player)
    
    return players


async def main():
    """主函数"""
    print("=" * 50)
    print("狼人杀游戏 - AgentScope 版本")
    print("=" * 50)
    
    # 加载配置
    config = load_config()
    
    # 选择策略计划
    print("\n可用的策略计划:")
    for plan in PlanStrategies.get_all_plans():
        print(f"  - {plan['name']}")
    
    plan_name = input("\n选择策略计划 (默认 default): ").strip() or "default"
    
    # 创建玩家
    print("\n正在创建玩家...")
    players = create_players(config, plan_name)
    
    # 创建并运行游戏
    game = WerewolfGame(players)
    result = await game.run()
    
    print(f"\n游戏结束，胜利方: {'好人' if result == 'good' else '狼人'}")


if __name__ == "__main__":
    asyncio.run(main())
