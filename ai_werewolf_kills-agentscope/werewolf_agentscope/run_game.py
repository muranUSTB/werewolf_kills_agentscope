# -*- coding: utf-8 -*-
"""运行狼人杀游戏"""
import asyncio
import json
import random
import sys
from pathlib import Path

# 添加路径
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
    return {
        "api_key": "",
        "base_url": "https://api.siliconflow.cn/v1",
        "model": ["deepseek-ai/DeepSeek-V3.1-Terminus"] * 12,
    }


def create_model(api_key: str, base_url: str, model_name: str) -> OpenAIChatModel:
    """创建语言模型"""
    return OpenAIChatModel(
        model_name=model_name,
        api_key=api_key,
        stream=False,  # 关闭流式输出以加快速度
        client_args={"base_url": base_url},
    )


def create_players(config: dict, plan_name: str = "default") -> list[WerewolfPlayerAgent]:
    """创建玩家"""
    api_key = config.get("api_key", "")
    base_url = config.get("base_url", "https://api.siliconflow.cn/v1")
    model_list = config.get("model", ["deepseek-ai/DeepSeek-V3.1-Terminus"] * 12)
    
    plan = PlanStrategies.get_plan_by_name(plan_name)
    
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
        player.set_console_output_enabled(False)
        players.append(player)
    
    return players


async def main():
    """主函数"""
    print("=" * 50)
    print("狼人杀游戏 - AgentScope 版本")
    print("=" * 50)
    
    config = load_config()
    
    print("\n可用的策略计划:")
    for plan in PlanStrategies.get_all_plans():
        print(f"  - {plan['name']}")
    
    plan_name = input("\n选择策略计划 (默认 default): ").strip() or "default"
    
    print("\n正在创建玩家...")
    players = create_players(config, plan_name)
    
    print("正在运行游戏...")
    game = WerewolfGame(players)  # 不限制回合数
    result = await game.run()
    
    print(f"\n游戏结束，胜利方: {'好人' if result == 'good' else '狼人' if result == 'bad' else '平局'}")


if __name__ == "__main__":
    asyncio.run(main())
