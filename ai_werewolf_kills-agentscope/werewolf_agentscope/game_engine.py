# -*- coding: utf-8 -*-
"""狼人杀游戏引擎 - 用于 WebUI 集成"""
import asyncio
import json
import random
import sys
from pathlib import Path
from typing import Any, Optional

# 添加 agentscope 到路径
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "agentscope" / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "agentscope" / "src"))

from agentscope.model import OpenAIChatModel

try:
    from .agents import WerewolfPlayerAgent, ModeratorAgent
    from .game_state import GameState, PlayerManager
    from .prompts import GamePrompts, PlanStrategies
except ImportError:
    from agents import WerewolfPlayerAgent, ModeratorAgent
    from game_state import GameState, PlayerManager
    from prompts import GamePrompts, PlanStrategies


class GameIO:
    """游戏 IO 接口 - 用于与 WebUI 交互"""
    
    def write(self, text: str) -> None:
        """输出文本"""
        print(text)
    
    def flush(self) -> None:
        """刷新输出"""
        pass
    
    def ask(self, prompt: str = "") -> str:
        """请求用户输入"""
        return input(prompt)


class WerewolfGameEngine:
    """狼人杀游戏引擎"""

    def __init__(self, io: Optional[GameIO] = None) -> None:
        """初始化游戏引擎
        
        Args:
            io: IO 接口，用于输入输出
        """
        self.io = io or GameIO()
        self.moderator = ModeratorAgent()
        self.player_manager = PlayerManager()
        self.state = GameState()
        self.max_rounds = 20
        self.config: dict = {}
        
        # 禁用 Agent 的控制台输出，使用自定义 IO
        self.moderator.set_console_output_enabled(False)

    def _output(self, text: str) -> None:
        """输出文本"""
        self.io.write(text + "\n")

    def _input(self, prompt: str = "") -> str:
        """请求输入"""
        return self.io.ask(prompt)

    def load_config(self) -> dict:
        """加载配置"""
        config_path = REPO_ROOT / "env.json"
        if config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {
            "api_key": "",
            "base_url": "https://openrouter.ai/api/v1",
            "model": ["x-ai/grok-4-fast"] * 8,
        }

    def create_model(self, model_name: str) -> OpenAIChatModel:
        """创建语言模型"""
        return OpenAIChatModel(
            model_name=model_name,
            api_key=self.config.get("api_key", ""),
            stream=True,
            client_args={"base_url": self.config.get("base_url", "")},
        )

    def setup_players(self, plan_name: str = "default") -> None:
        """设置玩家"""
        model_list = self.config.get("model", ["x-ai/grok-4-fast"] * 12)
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
        
        for i, ((role, role_plan), model_name) in enumerate(zip(roles, model_list), 1):
            model = self.create_model(model_name)
            player = WerewolfPlayerAgent(
                name=f"玩家{i}",
                role=role,
                number=i,
                model=model,
                plan=role_plan,
            )
            player.set_console_output_enabled(False)
            self.player_manager.add_player(player)

    async def run_async(self) -> str:
        """异步运行游戏"""
        # 初始化
        self._output("=" * 50)
        self._output("狼人杀游戏 - AgentScope 版本")
        self._output("=" * 50)
        
        self.config = self.load_config()
        
        # 选择策略
        self._output("\n可用的策略计划:")
        for plan in PlanStrategies.get_all_plans():
            self._output(f"  - {plan['name']}")
        
        plan_name = self._input("\n选择策略计划 (默认 default): ").strip() or "default"
        
        # 创建玩家
        self._output("\n正在创建玩家...")
        self.setup_players(plan_name)
        
        # 打印玩家信息
        self._output("\n游戏开始")
        self._output("=" * 50)
        self._print_table()
        
        # 通知狼人队友
        await self._notify_wolf_teammates()
        
        # 游戏主循环
        for round_num in range(1, self.max_rounds + 1):
            self._output(f"\n{'=' * 20} 第 {round_num} 轮 {'=' * 20}")
            
            await self._night_phase()
            await self._resolve_night_deaths()
            
            result = self.player_manager.check_game_over()
            if result:
                await self._announce_winner(result)
                return result
            
            await self._day_phase()
            
            result = self.player_manager.check_game_over()
            if result:
                await self._announce_winner(result)
                return result
            
            self.state.next_night()
        
        self._output("游戏超过最大回合数，平局")
        return "draw"

    def _print_table(self) -> None:
        """打印玩家信息表"""
        self._output("座位号 | 角色     | 阵营   | 状态")
        self._output("-" * 40)
        for p in sorted(self.player_manager.players, key=lambda x: x.number):
            faction = "狼人" if p.is_wolf else "好人"
            status = "存活" if p.alive else "死亡"
            self._output(f"{p.number}      | {p.role_name:<6} | {faction:<4} | {status}")

    async def _notify_wolf_teammates(self) -> None:
        """通知狼人队友"""
        wolves = self.player_manager.wolves
        for wolf in wolves:
            teammates = [w.number for w in wolves if w != wolf]
            teammates_str = "和".join(str(t) for t in teammates)
            msg = await self.moderator.reply(
                GamePrompts.WOLF_TEAMMATES.format(teammates=teammates_str)
            )
            await wolf.observe(msg)

    async def _night_phase(self) -> None:
        """夜晚阶段"""
        self.state.reset_night()
        self._output(f"\n{'-' * 15} 夜晚阶段：第{self.state.night_count}夜 {'-' * 15}")
        
        await self._broadcast(GamePrompts.NIGHT_BEGIN)
        await self._guard_action()
        await self._wolf_action()
        await self._witch_action()
        await self._prophet_action()

    async def _guard_action(self) -> None:
        """守卫行动"""
        self._output("\n[守卫回合]")
        guard = self.player_manager.guard
        
        if guard is None or not guard.alive:
            self._output("守卫已死亡，跳过")
            return
        
        msg = await self.moderator.reply(GamePrompts.GUARD_ACTION)
        reply = await guard.reply(msg)
        target = guard.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
        
        if target == self.state.prev_protect:
            self._output("守卫不能连续守护同一人，守护无效")
            self.state.protect_target = 0
        else:
            self.state.protect_target = target or 0
            self._output(f"守卫守护 {self.state.protect_target} 号玩家")

    async def _wolf_action(self) -> None:
        """狼人行动"""
        self._output("\n[狼人回合]")
        wolves = self.player_manager.alive_wolves
        
        if not wolves:
            self._output("狼人全部死亡，跳过")
            return
        
        targets = []
        for wolf in wolves:
            msg = await self.moderator.reply(GamePrompts.WOLF_OPEN)
            reply = await wolf.reply(msg)
            target = wolf.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
            targets.append((wolf, target or 0))
            self._output(f"{wolf.number}号狼人选择刀 {target or 0} 号")
        
        target_votes = {}
        for wolf, target in targets:
            target_votes[target] = target_votes.get(target, 0) + 1
        
        max_votes = max(target_votes.values())
        top_targets = [t for t, v in target_votes.items() if v == max_votes]
        
        if len(top_targets) == 1:
            final_target = top_targets[0]
        else:
            chosen_wolf = random.choice(wolves)
            other_targets = [t for w, t in targets if w != chosen_wolf]
            msg = await self.moderator.reply(
                GamePrompts.WOLF_RECHOOSE.format(targets="和".join(str(t) for t in other_targets))
            )
            reply = await chosen_wolf.reply(msg)
            final_target = chosen_wolf.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content)) or 0
        
        self.state.wolf_target = final_target
        
        result_msg = await self.moderator.reply(GamePrompts.WOLF_RESULT.format(target=final_target))
        for wolf in wolves:
            await wolf.observe(result_msg)
        
        self._output(f"狼人最终选择刀 {final_target} 号玩家")

    async def _witch_action(self) -> None:
        """女巫行动"""
        self._output("\n[女巫回合]")
        witch = self.player_manager.witch
        
        if witch is None or not witch.alive:
            self._output("女巫已死亡，跳过")
            return
        
        await witch.observe(await self.moderator.reply(GamePrompts.WITCH_OPEN))
        
        if not witch.has_antidote and not witch.has_poison:
            await witch.observe(await self.moderator.reply(GamePrompts.WITCH_NO_POTION))
            self._output("女巫没有药了")
            return
        
        if witch.has_antidote and self.state.wolf_target != 0:
            msg = await self.moderator.reply(
                GamePrompts.WITCH_ANTIDOTE.format(target=self.state.wolf_target)
            )
            reply = await witch.reply(msg)
            choice = witch.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
            
            if choice == 1:
                witch.has_antidote = False
                self.state.saved = True
                self._output(f"女巫使用解药救了 {self.state.wolf_target} 号玩家")
        
        if witch.has_poison and not self.state.saved:
            msg = await self.moderator.reply(GamePrompts.WITCH_POISON)
            reply = await witch.reply(msg)
            choice = witch.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
            
            if choice == 1:
                msg = await self.moderator.reply(GamePrompts.WITCH_POISON_TARGET)
                reply = await witch.reply(msg)
                target = witch.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
                
                if target:
                    witch.has_poison = False
                    self.state.witch_target = target
                    self._output(f"女巫使用毒药毒了 {target} 号玩家")

    async def _prophet_action(self) -> None:
        """预言家行动"""
        self._output("\n[预言家回合]")
        prophet = self.player_manager.prophet
        
        if prophet is None or not prophet.alive:
            self._output("预言家已死亡，跳过")
            return
        
        msg = await self.moderator.reply(GamePrompts.PROPHET_ACTION)
        reply = await prophet.reply(msg)
        target = prophet.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
        
        if target:
            target_player = self.player_manager.get_by_number(target)
            if target_player:
                if target_player.is_wolf:
                    result_msg = await self.moderator.reply(GamePrompts.PROPHET_RESULT_BAD)
                    self._output(f"预言家查验 {target} 号玩家，是坏人")
                else:
                    result_msg = await self.moderator.reply(GamePrompts.PROPHET_RESULT_GOOD)
                    self._output(f"预言家查验 {target} 号玩家，是好人")
                await prophet.observe(result_msg)

    async def _resolve_night_deaths(self) -> None:
        """结算夜晚死亡"""
        self._output(f"\n{'-' * 15} 白天阶段：第{self.state.night_count + 1}天 {'-' * 15}")
        await self._broadcast(GamePrompts.DAY_BEGIN)
        
        dead_players = []
        
        if self.state.wolf_target != 0 and not self.state.saved:
            if self.state.wolf_target != self.state.protect_target:
                dead_players.append(self.state.wolf_target)
            elif self.state.saved:
                dead_players.append(self.state.wolf_target)
        
        if self.state.witch_target != 0:
            if self.state.witch_target != self.state.protect_target:
                if self.state.witch_target not in dead_players:
                    dead_players.append(self.state.witch_target)
        
        for number in dead_players:
            player = self.player_manager.get_by_number(number)
            if player:
                player.kill()
                self.state.tonight_dead.append(number)
        
        if len(dead_players) == 0:
            await self._broadcast(GamePrompts.PEACEFUL_NIGHT)
            self._output("平安夜，无人死亡")
        elif len(dead_players) == 1:
            await self._broadcast(GamePrompts.DEATH_ANNOUNCE_ONE.format(player=dead_players[0]))
            self._output(f"{dead_players[0]} 号玩家死亡")
        else:
            await self._broadcast(GamePrompts.DEATH_ANNOUNCE_TWO.format(
                player1=dead_players[0], player2=dead_players[1]
            ))
            self._output(f"{dead_players[0]} 号和 {dead_players[1]} 号玩家死亡")
        
        result = self.player_manager.check_game_over()
        if result:
            return
        
        await self._last_words_phase()

    async def _last_words_phase(self) -> None:
        """遗言阶段"""
        if self.state.night_count == 1:
            await self._broadcast(GamePrompts.FIRST_NIGHT_NO_WORDS)
            return
        
        for number in self.state.tonight_dead:
            player = self.player_manager.get_by_number(number)
            if player:
                msg = await self.moderator.reply(GamePrompts.LAST_WORDS)
                reply = await player.reply(msg)
                words = player.extract_content(reply.content if isinstance(reply.content, str) else str(reply.content)) or "无遗言"
                await self._broadcast(GamePrompts.LAST_WORDS_ANNOUNCE.format(player=number, words=words))

    async def _day_phase(self) -> None:
        """白天阶段"""
        await self._speech_phase()
        voted_out = await self._vote_phase()
        
        if voted_out:
            player = self.player_manager.get_by_number(voted_out)
            if player:
                player.kill()
                result = self.player_manager.check_game_over()
                if result:
                    return
                
                if player.role == "wolf_king":
                    await self._wolf_king_death(player)
                    result = self.player_manager.check_game_over()
                    if result:
                        return
                else:
                    msg = await self.moderator.reply(GamePrompts.LAST_WORDS)
                    reply = await player.reply(msg)
                    words = player.extract_content(reply.content if isinstance(reply.content, str) else str(reply.content)) or "无遗言"
                    await self._broadcast(GamePrompts.LAST_WORDS_ANNOUNCE.format(player=voted_out, words=words))

    async def _speech_phase(self) -> None:
        """发言阶段"""
        self._output("\n[发言阶段]")
        await self._broadcast(GamePrompts.SPEECH_BEGIN)
        
        order = list(range(1, 13))
        if self.state.night_count % 2 == 0:
            order = order[::-1]
        
        for number in order:
            player = self.player_manager.get_by_number(number)
            if player and player.alive:
                msg = await self.moderator.reply(GamePrompts.SPEECH_PROMPT)
                reply = await player.reply(msg)
                speech = player.extract_content(reply.content if isinstance(reply.content, str) else str(reply.content)) or "无发言"
                await self._broadcast(GamePrompts.SPEECH_ANNOUNCE.format(player=number, speech=speech))
                self._output(f"{number}号玩家发言: {speech[:50]}...")
            else:
                await self._broadcast(GamePrompts.PLAYER_DEAD_SKIP.format(player=number))

    async def _vote_phase(self) -> Optional[int]:
        """投票阶段"""
        self._output("\n[投票阶段]")
        await self._broadcast(GamePrompts.VOTE_BEGIN)
        
        votes = {}
        order = list(range(1, 13))
        if self.state.night_count % 2 == 0:
            order = order[::-1]
        
        for number in order:
            player = self.player_manager.get_by_number(number)
            if player and player.alive:
                reply = await player.reply()
                target = player.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
                
                if target and target != 0:
                    votes[target] = votes.get(target, 0) + 1
                    await self._broadcast(GamePrompts.VOTE_ANNOUNCE.format(player=number, target=target))
                    self._output(f"{number}号投给 {target}号")
                else:
                    await self._broadcast(GamePrompts.VOTE_ABSTAIN.format(player=number))
                    self._output(f"{number}号弃票")
            else:
                await self._broadcast(GamePrompts.VOTE_DEAD_SKIP.format(player=number))
        
        if not votes:
            await self._broadcast(GamePrompts.VOTE_ALL_ABSTAIN)
            return None
        
        max_votes = max(votes.values())
        top_targets = [t for t, v in votes.items() if v == max_votes]
        
        if len(top_targets) > 1:
            await self._broadcast(GamePrompts.VOTE_TIE)
            self._output("平票，无人出局")
            return None
        
        voted_out = top_targets[0]
        await self._broadcast(GamePrompts.VOTE_RESULT.format(player=voted_out))
        self._output(f"{voted_out}号玩家被投票出局")
        return voted_out

    async def _wolf_king_death(self, wolf_king: WerewolfPlayerAgent) -> None:
        """狼王死亡技能"""
        self._output("\n[狼王技能]")
        msg = await self.moderator.reply(GamePrompts.WOLF_KING_DEATH)
        reply = await wolf_king.reply(msg)
        target = wolf_king.extract_target(reply.content if isinstance(reply.content, str) else str(reply.content))
        
        if target and target != 0:
            target_player = self.player_manager.get_by_number(target)
            if target_player and target_player.alive:
                target_player.kill()
                await self._broadcast(GamePrompts.WOLF_KING_KILL.format(
                    wolf_king=wolf_king.number, target=target
                ))
                self._output(f"狼王带走了 {target} 号玩家")

    async def _announce_winner(self, winner: str) -> None:
        """宣布胜利方"""
        self._output("\n" + "=" * 50)
        if winner == "good":
            await self._broadcast(GamePrompts.GOOD_WIN)
            self._output("好人阵营胜利！")
        else:
            await self._broadcast(GamePrompts.BAD_WIN)
            self._output("狼人阵营胜利！")
        self._output("=" * 50)
        self._print_table()

    async def _broadcast(self, content: str) -> None:
        """广播消息"""
        msg = await self.moderator.reply(content)
        for player in self.player_manager.alive_players:
            await player.observe(msg)


def run(io: GameIO) -> None:
    """运行游戏 - WebUI 入口点"""
    engine = WerewolfGameEngine(io)
    asyncio.run(engine.run_async())
