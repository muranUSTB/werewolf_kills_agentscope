# -*- coding: utf-8 -*-
"""狼人杀游戏主逻辑 - 严格信息隔离版本"""
import random
import sys
from pathlib import Path
from typing import Optional, List
from datetime import datetime
import json

# 确保路径正确
_CURRENT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _CURRENT_DIR.parent
if str(_REPO_ROOT / "agentscope" / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "agentscope" / "src"))

from agentscope.pipeline import MsgHub

try:
    from .agents import WerewolfPlayerAgent, ModeratorAgent
    from .game_state import GameState, PlayerManager
    from .prompts import GamePrompts
except ImportError:
    from agents import WerewolfPlayerAgent, ModeratorAgent
    from game_state import GameState, PlayerManager
    from prompts import GamePrompts


class WerewolfGame:
    """狼人杀游戏 - 严格信息隔离"""

    def __init__(
        self,
        players: List[WerewolfPlayerAgent],
        max_rounds: int = 50,
    ) -> None:
        """初始化游戏"""
        assert len(players) == 12, "狼人杀需要12名玩家"
        
        self.moderator = ModeratorAgent()
        self.player_manager = PlayerManager()
        self.state = GameState()
        self.max_rounds = max_rounds
        
        for player in players:
            self.player_manager.add_player(player)
            try:
                player.set_logger(self._log)
            except Exception:
                pass
        
        # 初始化日志
        self.game_log = []
        self.log_file = None
        self._init_log()

    async def run(self) -> str:
        """运行游戏"""
        print("\n" + "=" * 50)
        print("游戏开始")
        print("=" * 50)
        self.player_manager.print_table()
        print()

        # 只通知狼人队友信息（私密）
        await self._notify_wolf_teammates()

        for round_num in range(1, self.max_rounds + 1):
            print(f"\n{'=' * 20} 第 {round_num} 轮 {'=' * 20}")
            
            self._log_night(self.state.night_count)
            await self._night_phase()
            await self._resolve_night_deaths()
            
            result = self.player_manager.check_game_over()
            if result:
                await self._announce_winner(result)
                self._log_result(result)
                return result
            
            self._log_day(self.state.night_count + 1)
            await self._day_phase()
            
            result = self.player_manager.check_game_over()
            if result:
                await self._announce_winner(result)
                self._log_result(result)
                return result
            
            self.state.next_night()

        await self._broadcast_public("游戏超过最大回合数，平局")
        self._log_result("draw")
        return "draw"

    # ==================== 私密消息方法 ====================
    
    async def _send_private(self, player: WerewolfPlayerAgent, content: str) -> None:
        """发送私密消息给单个玩家（只有该玩家能看到）"""
        msg = await self.moderator.announce(content)
        await player.observe(msg)
        self._log(f"[主持人(私密->{player.number})] {content}")

    async def _send_to_wolves(self, content: str) -> None:
        """发送消息给所有存活狼人（只有狼人能看到）"""
        msg = await self.moderator.announce(content)
        for wolf in self.player_manager.alive_wolves:
            await wolf.observe(msg)
        self._log(f"[主持人(狼人阵营)] {content}")

    async def _broadcast_public(self, content: str) -> None:
        """广播公开消息给所有存活玩家（所有人都能看到）"""
        msg = await self.moderator.announce(content)
        for player in self.player_manager.alive_players:
            await player.observe(msg)
        self._log(f"[主持人] {content}")

    # ==================== 狼人队友通知 ====================

    async def _notify_wolf_teammates(self) -> None:
        """通知狼人队友信息（私密，只有狼人知道）"""
        wolves = self.player_manager.wolves
        for wolf in wolves:
            teammates = [w.number for w in wolves if w != wolf]
            teammates_str = "和".join(str(t) for t in teammates)
            # 私密通知每个狼人
            await self._send_private(
                wolf,
                GamePrompts.WOLF_TEAMMATES.format(teammates=teammates_str)
            )

    # ==================== 夜晚阶段 ====================

    async def _night_phase(self) -> None:
        """夜晚阶段"""
        self.state.reset_night()
        print(f"\n{'-' * 15} 夜晚阶段：第{self.state.night_count}夜 {'-' * 15}")
        
        # 公开：天黑了（所有人知道进入夜晚）
        await self._broadcast_public(GamePrompts.NIGHT_BEGIN)
        
        # 各角色行动（私密）
        await self._guard_action()
        await self._wolf_action()
        await self._witch_action()
        await self._prophet_action()

    async def _guard_action(self) -> None:
        """守卫行动（私密）"""
        print("\n[守卫回合]")
        self._log("[守卫回合]")
        guard = self.player_manager.guard
        
        if guard is None or not guard.alive:
            print("守卫已死亡，跳过")
            self._log("守卫已死亡，跳过")
            return
        
        # 私密：只有守卫收到行动提示
        msg = await self.moderator.announce(GamePrompts.GUARD_ACTION)
        reply = await guard.reply(msg)
        
        target = guard.extract_target(
            reply.content if isinstance(reply.content, str) else str(reply.content)
        )
        
        if target == self.state.prev_protect:
            print("守卫不能连续守护同一人，守护无效")
            self._log("守卫不能连续守护同一人，守护无效")
            self.state.protect_target = 0
            # 私密通知守卫
            await self._send_private(guard, "你不能连续两晚守护同一人，本次守护无效")
        else:
            self.state.protect_target = target or 0
            print(f"守卫守护 {self.state.protect_target} 号玩家")
            self._log(f"守卫守护 {self.state.protect_target} 号玩家")
        
        guard.last_protect = self.state.protect_target

    async def _wolf_action(self) -> None:
        """狼人行动 - 使用 MsgHub 进行讨论"""
        print("\n[狼人回合]")
        self._log("[狼人回合]")
        wolves = self.player_manager.alive_wolves
        
        if not wolves:
            print("狼人全部死亡，跳过")
            return
        
        # 使用 MsgHub 让狼人进行讨论
        async with MsgHub(
            participants=wolves,
            enable_auto_broadcast=True,
            announcement=await self.moderator.announce(
                "狼人请睁眼，你们可以讨论今晚要刀谁。请充分讨论后达成共识。"
            ),
            name="wolves_discussion",
        ) as wolves_hub:
            # 狼人讨论阶段 - 让每个狼人发表意见
            print("狼人讨论中...")
            self._log("狼人讨论中...")
            for i in range(2):  # 2 轮讨论
                print(f"  讨论第 {i+1} 轮:")
                self._log(f"讨论第 {i+1} 轮")
                for wolf in wolves:
                    if wolf.alive:
                        # 给狼人明确的讨论提示
                        discussion_prompt = await self.moderator.announce(
                            f"请发表你对今晚刀谁的意见（简短发言，不要输出[[]]）"
                        )
                        self._log("[主持人] 请发表你对今晚刀谁的意见（简短发言，不要输出[[]]）")
                        reply = await wolf.reply(discussion_prompt)
                        content = reply.content if isinstance(reply.content, str) else str(reply.content)
                        # 只显示前100个字符
                        display_content = content[:100].replace("\n", " ")
                        print(f"    {wolf.number}号狼人: {display_content}...")
                        self._log(f"{wolf.number}号狼人: {display_content}")
            
            # 讨论后进行投票
            print("狼人投票中...")
            self._log("狼人投票中...")
            wolves_hub.set_auto_broadcast(False)  # 关闭自动广播以隐藏投票
            
            targets = []
            for wolf in wolves:
                msg = await self.moderator.announce(
                    "请投票选择今晚要刀谁（回答玩家编号，放在[[]]里）"
                )
                self._log("[主持人] 请投票选择今晚要刀谁（回答玩家编号，放在[[]]里）")
                reply = await wolf.reply(msg)
                target = wolf.extract_target(
                    reply.content if isinstance(reply.content, str) else str(reply.content)
                )
                targets.append((wolf, target or 0))
                print(f"{wolf.number}号狼人投票刀 {target or 0} 号")
                self._log(f"{wolf.number}号狼人投票刀 {target or 0} 号")
        
        # 统计投票结果
        target_votes = {}
        for wolf, target in targets:
            target_votes[target] = target_votes.get(target, 0) + 1
        
        max_votes = max(target_votes.values())
        top_targets = [t for t, v in target_votes.items() if v == max_votes]
        
        if len(top_targets) == 1:
            final_target = top_targets[0]
        else:
            # 平票时随机选一个狼人重新选择
            chosen_wolf = random.choice(wolves)
            other_targets = [t for w, t in targets if w != chosen_wolf]
            msg = await self.moderator.announce(
                f"狼人投票平票（{other_targets}），{chosen_wolf.number}号狼人请重新选择"
            )
            self._log(f"[主持人] 狼人投票平票（{other_targets}），{chosen_wolf.number}号狼人请重新选择")
            reply = await chosen_wolf.reply(msg)
            final_target = chosen_wolf.extract_target(
                reply.content if isinstance(reply.content, str) else str(reply.content)
            ) or 0
        
        self.state.wolf_target = final_target
        
        # 私密：只通知狼人最终结果
        await self._send_to_wolves(
            GamePrompts.WOLF_RESULT.format(target=final_target)
        )
        print(f"狼人最终选择刀 {final_target} 号玩家")
        self._log(f"狼人最终选择刀 {final_target} 号玩家")

    async def _witch_action(self) -> None:
        """女巫行动（私密）"""
        print("\n[女巫回合]")
        self._log("[女巫回合]")
        witch = self.player_manager.witch
        
        if witch is None or not witch.alive:
            print("女巫已死亡，跳过")
            self._log("女巫已死亡，跳过")
            return
        
        # 私密：只有女巫收到行动提示
        await self._send_private(witch, GamePrompts.WITCH_OPEN)
        
        if not witch.has_antidote and not witch.has_poison:
            await self._send_private(witch, GamePrompts.WITCH_NO_POTION)
            print("女巫没有药了")
            self._log("女巫没有药了")
            return
        
        # 解药（私密：只有女巫知道谁被刀了）
        if witch.has_antidote and self.state.wolf_target != 0:
            msg = await self.moderator.announce(
                GamePrompts.WITCH_ANTIDOTE.format(target=self.state.wolf_target)
            )
            self._log(GamePrompts.WITCH_ANTIDOTE.format(target=self.state.wolf_target))
            reply = await witch.reply(msg)
            choice = witch.extract_target(
                reply.content if isinstance(reply.content, str) else str(reply.content)
            )
            
            if choice == 1:
                witch.has_antidote = False
                self.state.saved = True
                print(f"女巫使用解药救了 {self.state.wolf_target} 号玩家")
                self._log(f"女巫使用解药救了 {self.state.wolf_target} 号玩家")
        
        # 毒药（私密）
        if witch.has_poison and not self.state.saved:
            msg = await self.moderator.announce(GamePrompts.WITCH_POISON)
            self._log(GamePrompts.WITCH_POISON)
            reply = await witch.reply(msg)
            choice = witch.extract_target(
                reply.content if isinstance(reply.content, str) else str(reply.content)
            )
            
            if choice == 1:
                msg = await self.moderator.announce(GamePrompts.WITCH_POISON_TARGET)
                self._log(GamePrompts.WITCH_POISON_TARGET)
                reply = await witch.reply(msg)
                target = witch.extract_target(
                    reply.content if isinstance(reply.content, str) else str(reply.content)
                )
                
                if target:
                    witch.has_poison = False
                    self.state.witch_target = target
                    print(f"女巫使用毒药毒了 {target} 号玩家")
                    self._log(f"女巫使用毒药毒了 {target} 号玩家")
        
        await self._send_private(witch, GamePrompts.WITCH_CLOSE)

    async def _prophet_action(self) -> None:
        """预言家行动（私密）"""
        print("\n[预言家回合]")
        self._log("[预言家回合]")
        prophet = self.player_manager.prophet
        
        if prophet is None or not prophet.alive:
            print("预言家已死亡，跳过")
            self._log("预言家已死亡，跳过")
            return
        
        # 私密：只有预言家收到行动提示
        msg = await self.moderator.announce(GamePrompts.PROPHET_ACTION)
        self._log(GamePrompts.PROPHET_ACTION)
        reply = await prophet.reply(msg)
        target = prophet.extract_target(
            reply.content if isinstance(reply.content, str) else str(reply.content)
        )
        
        if target:
            target_player = self.player_manager.get_by_number(target)
            if target_player:
                # 私密：只有预言家知道查验结果
                if target_player.is_wolf:
                    await self._send_private(prophet, GamePrompts.PROPHET_RESULT_BAD)
                    print(f"预言家查验 {target} 号玩家，是坏人")
                    self._log(f"预言家查验 {target} 号玩家，是坏人")
                else:
                    await self._send_private(prophet, GamePrompts.PROPHET_RESULT_GOOD)
                    print(f"预言家查验 {target} 号玩家，是好人")
                    self._log(f"预言家查验 {target} 号玩家，是好人")

    # ==================== 白天阶段 ====================

    async def _resolve_night_deaths(self) -> None:
        """结算夜晚死亡（公开）"""
        print(f"\n{'-' * 15} 白天阶段：第{self.state.night_count + 1}天 {'-' * 15}")
        self._log(f"白天阶段：第{self.state.night_count + 1}天")
        
        # 公开：天亮了
        await self._broadcast_public(GamePrompts.DAY_BEGIN)
        
        dead_players = []
        
        # 计算死亡
        # 规则：假如守卫和女巫同时守/救狼人刀的对象，目标仍旧死亡
        if self.state.wolf_target != 0:
            # 狼人刀的目标
            if self.state.wolf_target == self.state.protect_target and self.state.saved:
                # 守卫和女巫同时作用在狼人刀的目标上，目标仍旧死亡
                dead_players.append(self.state.wolf_target)
            elif self.state.wolf_target != self.state.protect_target and not self.state.saved:
                # 没有守卫保护，也没有女巫救，目标死亡
                dead_players.append(self.state.wolf_target)
            elif self.state.wolf_target != self.state.protect_target and self.state.saved:
                # 女巫救了但守卫没守，目标不死
                pass
            # 其他情况：守卫守护但女巫没救，目标不死
        
        # 女巫毒的目标
        if self.state.witch_target != 0:
            if self.state.witch_target != self.state.protect_target:
                if self.state.witch_target not in dead_players:
                    dead_players.append(self.state.witch_target)
        
        # 执行死亡并记录死亡类型
        death_types = {}  # number -> death_type
        for number in dead_players:
            player = self.player_manager.get_by_number(number)
            if player:
                player.kill()
                self.state.tonight_dead.append(number)
                # 记录死亡类型
                if number == self.state.wolf_target and number != self.state.protect_target:
                    death_types[number] = "wolf"
                    self._log_death(number, "狼人击杀")
                elif number == self.state.witch_target:
                    death_types[number] = "poison"
                    self._log_death(number, "女巫毒杀")
        
        # 公开：公告死亡（所有人都知道谁死了）
        if len(dead_players) == 0:
            await self._broadcast_public(GamePrompts.PEACEFUL_NIGHT)
            print("平安夜，无人死亡")
            self._log("平安夜，无人死亡")
        elif len(dead_players) == 1:
            await self._broadcast_public(
                GamePrompts.DEATH_ANNOUNCE_ONE.format(player=dead_players[0])
            )
            print(f"{dead_players[0]} 号玩家死亡")
            self._log(f"{dead_players[0]} 号玩家死亡")
        else:
            await self._broadcast_public(
                GamePrompts.DEATH_ANNOUNCE_TWO.format(
                    player1=dead_players[0], player2=dead_players[1]
                )
            )
            print(f"{dead_players[0]} 号和 {dead_players[1]} 号玩家死亡")
            self._log(f"{dead_players[0]} 号和 {dead_players[1]} 号玩家死亡")
        
        result = self.player_manager.check_game_over()
        if result:
            return
        
        await self._last_words_phase(death_types)

    async def _last_words_phase(self, death_types: dict = None) -> None:
        """遗言阶段（公开）"""
        if death_types is None:
            death_types = {}
            
        if self.state.night_count == 1:
            await self._broadcast_public(GamePrompts.FIRST_NIGHT_NO_WORDS)
            return
        
        for number in self.state.tonight_dead:
            player = self.player_manager.get_by_number(number)
            if player:
                # 检查是否能发动技能（狼王或猎人）
                death_type = death_types.get(number, "unknown")
                await self._check_death_skill(player, death_type)
                result = self.player_manager.check_game_over()
                if result:
                    return
                
                # 私密：只有死者收到遗言提示
                msg = await self.moderator.announce(GamePrompts.LAST_WORDS)
                reply = await player.reply(msg)
                words = player.extract_content(
                    reply.content if isinstance(reply.content, str) else str(reply.content)
                ) or "无遗言"
                # 公开：遗言内容所有人都能听到
                await self._broadcast_public(
                    GamePrompts.LAST_WORDS_ANNOUNCE.format(player=number, words=words)
                )

    async def _day_phase(self) -> None:
        """白天阶段"""
        await self._speech_phase()
        voted_out = await self._vote_phase()
        
        if voted_out:
            player = self.player_manager.get_by_number(voted_out)
            if player:
                player.kill()
                self._log_death(voted_out, "投票出局")
                self._log(f"{voted_out}号玩家被投票出局")
                
                result = self.player_manager.check_game_over()
                if result:
                    return
                
                # 检查是否能发动技能（狼王或猎人）
                await self._check_death_skill(player, "vote")
                
                result = self.player_manager.check_game_over()
                if result:
                    return
                
                # 私密：只有死者收到遗言提示
                msg = await self.moderator.announce(GamePrompts.LAST_WORDS)
                reply = await player.reply(msg)
                words = player.extract_content(
                    reply.content if isinstance(reply.content, str) else str(reply.content)
                ) or "无遗言"
                # 公开：遗言内容所有人都能听到
                await self._broadcast_public(
                    GamePrompts.LAST_WORDS_ANNOUNCE.format(player=voted_out, words=words)
                )

    async def _speech_phase(self) -> None:
        """发言阶段（公开）"""
        print("\n[发言阶段]")
        self._log("[发言阶段]")
        # 公开：发言规则所有人都知道
        await self._broadcast_public(GamePrompts.SPEECH_BEGIN)
        
        order = list(range(1, 13))
        if self.state.night_count % 2 == 0:
            order = order[::-1]
        
        for number in order:
            player = self.player_manager.get_by_number(number)
            if player and player.alive:
                # 私密：只有当前发言者收到发言提示
                msg = await self.moderator.announce(GamePrompts.SPEECH_PROMPT)
                reply = await player.reply(msg)
                speech = player.extract_content(
                    reply.content if isinstance(reply.content, str) else str(reply.content)
                ) or "无发言"
                # 公开：发言内容所有人都能听到
                await self._broadcast_public(
                    GamePrompts.SPEECH_ANNOUNCE.format(player=number, speech=speech)
                )
                print(f"{number}号玩家发言: {speech[:50]}...")
                self._log(f"{number}号玩家发言: {speech}")
            else:
                # 公开：跳过死亡玩家
                await self._broadcast_public(
                    GamePrompts.PLAYER_DEAD_SKIP.format(player=number)
                )

    async def _vote_phase(self) -> Optional[int]:
        """投票阶段（公开）"""
        print("\n[投票阶段]")
        self._log("[投票阶段]")
        # 公开：投票规则所有人都知道
        await self._broadcast_public(GamePrompts.VOTE_BEGIN)
        
        votes = {}
        order = list(range(1, 13))
        if self.state.night_count % 2 == 0:
            order = order[::-1]
        
        for number in order:
            player = self.player_manager.get_by_number(number)
            if player and player.alive:
                # 玩家投票（基于自己已有的信息）
                reply = await player.reply()
                target = player.extract_target(
                    reply.content if isinstance(reply.content, str) else str(reply.content)
                )
                
                if target and target != 0:
                    votes[target] = votes.get(target, 0) + 1
                    # 公开：投票结果所有人都能看到
                    await self._broadcast_public(
                        GamePrompts.VOTE_ANNOUNCE.format(player=number, target=target)
                    )
                    print(f"{number}号投给 {target}号")
                    self._log(f"{number}号投给 {target}号")
                else:
                    await self._broadcast_public(
                        GamePrompts.VOTE_ABSTAIN.format(player=number)
                    )
                    print(f"{number}号弃票")
                    self._log(f"{number}号弃票")
            else:
                await self._broadcast_public(
                    GamePrompts.VOTE_DEAD_SKIP.format(player=number)
                )
        
        if not votes:
            await self._broadcast_public(GamePrompts.VOTE_ALL_ABSTAIN)
            return None
        
        max_votes = max(votes.values())
        top_targets = [t for t, v in votes.items() if v == max_votes]
        
        if len(top_targets) > 1:
            await self._broadcast_public(GamePrompts.VOTE_TIE)
            print("平票，无人出局")
            self._log("平票，无人出局")
            return None
        
        voted_out = top_targets[0]
        # 公开：投票结果所有人都知道
        await self._broadcast_public(GamePrompts.VOTE_RESULT.format(player=voted_out))
        print(f"{voted_out}号玩家被投票出局")
        self._log(f"{voted_out}号玩家被投票出局")
        return voted_out

    async def _check_death_skill(self, dead_player: WerewolfPlayerAgent, death_type: str) -> None:
        """检查死亡玩家是否能发动技能
        
        Args:
            dead_player: 死亡的玩家
            death_type: 死亡类型 ("vote" 投票, "poison" 毒药, "wolf" 狼人刀)
        """
        # 如果被女巫毒死，猎人无法发动技能
        if death_type == "poison" and dead_player.role == "hunter":
            await self._send_private(dead_player, GamePrompts.HUNTER_POISON_DEATH)
            dead_player.can_hunt = False
            return
        
        # 狼王被投票或毒死时可以发动技能
        if dead_player.role == "wolf_king" and dead_player.can_hunt and death_type in ("vote", "poison"):
            msg = await self.moderator.announce(GamePrompts.WOLF_KING_DEATH)
            self._log(GamePrompts.WOLF_KING_DEATH)
            reply = await dead_player.reply(msg)
            target = dead_player.extract_target(
                reply.content if isinstance(reply.content, str) else str(reply.content)
            )
            
            if target and target != 0:
                target_player = self.player_manager.get_by_number(target)
                if target_player and target_player.alive:
                    target_player.kill()
                    dead_player.can_hunt = False
                    # 公开：不公布身份，只说有人发动了技能
                    await self._broadcast_public(
                        GamePrompts.WOLF_KING_KILL.format(target=target)
                    )
                    print(f"有人发动了技能，带走了 {target} 号玩家")
                    self._log(f"有人发动了技能，带走了 {target} 号玩家")
        
        # 猎人被击杀时可以发动技能
        elif dead_player.role == "hunter" and dead_player.can_hunt and death_type in ("vote", "wolf"):
            msg = await self.moderator.announce(GamePrompts.HUNTER_DEATH)
            self._log(GamePrompts.HUNTER_DEATH)
            reply = await dead_player.reply(msg)
            target = dead_player.extract_target(
                reply.content if isinstance(reply.content, str) else str(reply.content)
            )
            
            if target and target != 0:
                target_player = self.player_manager.get_by_number(target)
                if target_player and target_player.alive:
                    target_player.kill()
                    dead_player.can_hunt = False
                    # 公开：不公布身份，只说有人发动了技能
                    await self._broadcast_public(
                        GamePrompts.HUNTER_KILL.format(target=target)
                    )
                    print(f"有人发动了技能，带走了 {target} 号玩家")
                    self._log(f"有人发动了技能，带走了 {target} 号玩家")

    async def _announce_winner(self, winner: str) -> None:
        """宣布胜利方（公开）"""
        print("\n" + "=" * 50)
        if winner == "good":
            await self._broadcast_public(GamePrompts.GOOD_WIN)
            print("好人阵营胜利！")
        else:
            await self._broadcast_public(GamePrompts.BAD_WIN)
            print("狼人阵营胜利！")
        print("=" * 50)
        self.player_manager.print_table()

    # ==================== 日志记录 ====================

    def _init_log(self) -> None:
        """初始化日志文件"""
        # 创建 logs 目录
        log_dir = _REPO_ROOT / "logs"
        log_dir.mkdir(exist_ok=True)
        
        # 生成日志文件名
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.log_file = log_dir / f"game_{timestamp}.log"
        
        # 写入游戏开始信息
        self._log("=" * 50)
        self._log(f"游戏开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self._log("=" * 50)
        self._log("")
        
        # 记录玩家信息
        self._log("玩家配置:")
        for player in sorted(self.player_manager.players, key=lambda x: x.number):
            faction = "狼人" if player.is_wolf else "好人"
            self._log(f"  {player.number}号 - {player.role_name} ({faction})")
        self._log("")

    def _log(self, message: str) -> None:
        """写入日志"""
        if self.log_file:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(message + "\n")
        # 同时添加到内存日志
        self.game_log.append(message)

    def _log_night(self, night_num: int) -> None:
        """记录夜晚阶段"""
        self._log("")
        self._log("=" * 50)
        self._log(f"第 {night_num} 夜")
        self._log("=" * 50)

    def _log_day(self, day_num: int) -> None:
        """记录白天阶段"""
        self._log("")
        self._log("=" * 50)
        self._log(f"第 {day_num} 天")
        self._log("=" * 50)

    def _log_action(self, role: str, action: str) -> None:
        """记录角色行动"""
        self._log(f"[{role}] {action}")

    def _log_death(self, player_num: int, death_type: str) -> None:
        """记录玩家死亡"""
        player = self.player_manager.get_by_number(player_num)
        if player:
            self._log(f"  {player_num}号玩家死亡 ({player.role_name}, 死因: {death_type})")

    def _log_result(self, winner: str) -> None:
        """记录游戏结果"""
        self._log("")
        self._log("=" * 50)
        self._log("游戏结束")
        self._log("=" * 50)
        self._log(f"胜利方: {'好人阵营' if winner == 'good' else '狼人阵营' if winner == 'bad' else '平局'}")
        self._log(f"结束时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        self._log("")
        
        # 记录最终存活玩家
        self._log("最终存活玩家:")
        for player in self.player_manager.alive_players:
            self._log(f"  {player.number}号 - {player.role_name}")
        
        self._log("")
        self._log("=" * 50)
        self._log(f"日志已保存到: {self.log_file}")
        self._log("=" * 50)
