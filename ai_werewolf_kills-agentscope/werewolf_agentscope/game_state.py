# -*- coding: utf-8 -*-
"""游戏状态管理"""
from typing import Optional, List, TYPE_CHECKING
from dataclasses import dataclass, field

if TYPE_CHECKING:
    from agents import WerewolfPlayerAgent


@dataclass
class GameState:
    """游戏状态"""
    night_count: int = 1
    wolf_target: int = 0  # 狼人刀的目标
    witch_target: int = 0  # 女巫毒的目标
    protect_target: int = 0  # 守卫守护的目标
    prev_protect: int = 0  # 上一晚守护的目标
    saved: bool = False  # 女巫是否使用解药
    tonight_dead: List[int] = field(default_factory=list)  # 今晚死亡的玩家

    def reset_night(self) -> None:
        """重置夜晚状态"""
        self.prev_protect = self.protect_target
        self.wolf_target = 0
        self.witch_target = 0
        self.protect_target = 0
        self.saved = False
        self.tonight_dead = []

    def next_night(self) -> None:
        """进入下一夜"""
        self.night_count += 1


class PlayerManager:
    """玩家管理器"""

    def __init__(self) -> None:
        self.players: List["WerewolfPlayerAgent"] = []
        self._number_to_player: dict[int, "WerewolfPlayerAgent"] = {}
        self._role_to_players: dict[str, List["WerewolfPlayerAgent"]] = {
            "villager": [],
            "prophet": [],
            "witch": [],
            "wolf": [],
            "wolf_king": [],
            "guard": [],
            "hunter": [],
        }

    def add_player(self, player: "WerewolfPlayerAgent") -> None:
        """添加玩家"""
        self.players.append(player)
        self._number_to_player[player.number] = player
        self._role_to_players[player.role].append(player)

    def get_by_number(self, number: int) -> Optional["WerewolfPlayerAgent"]:
        """根据座位号获取玩家"""
        return self._number_to_player.get(number)

    def get_by_role(self, role: str) -> List["WerewolfPlayerAgent"]:
        """根据角色获取玩家列表"""
        return self._role_to_players.get(role, [])

    @property
    def villagers(self) -> List["WerewolfPlayerAgent"]:
        """获取村民"""
        return self._role_to_players["villager"]

    @property
    def prophet(self) -> Optional["WerewolfPlayerAgent"]:
        """获取预言家"""
        prophets = self._role_to_players["prophet"]
        return prophets[0] if prophets else None

    @property
    def witch(self) -> Optional["WerewolfPlayerAgent"]:
        """获取女巫"""
        witches = self._role_to_players["witch"]
        return witches[0] if witches else None

    @property
    def wolves(self) -> List["WerewolfPlayerAgent"]:
        """获取所有狼人（包括狼王）"""
        return self._role_to_players["wolf"] + self._role_to_players["wolf_king"]

    @property
    def wolf_king(self) -> Optional["WerewolfPlayerAgent"]:
        """获取狼王"""
        kings = self._role_to_players["wolf_king"]
        return kings[0] if kings else None

    @property
    def guard(self) -> Optional["WerewolfPlayerAgent"]:
        """获取守卫"""
        guards = self._role_to_players["guard"]
        return guards[0] if guards else None

    @property
    def hunter(self) -> Optional["WerewolfPlayerAgent"]:
        """获取猎人"""
        hunters = self._role_to_players["hunter"]
        return hunters[0] if hunters else None

    @property
    def alive_players(self) -> List["WerewolfPlayerAgent"]:
        """获取存活玩家"""
        return [p for p in self.players if p.alive]

    @property
    def alive_numbers(self) -> List[int]:
        """获取存活玩家座位号"""
        return [p.number for p in self.alive_players]

    @property
    def alive_wolves(self) -> List["WerewolfPlayerAgent"]:
        """获取存活的狼人"""
        return [p for p in self.wolves if p.alive]

    @property
    def alive_good(self) -> List["WerewolfPlayerAgent"]:
        """获取存活的好人"""
        return [p for p in self.alive_players if not p.is_wolf]

    def check_game_over(self) -> Optional[str]:
        """检查游戏是否结束
        
        Returns:
            None: 游戏继续
            "good": 好人胜利
            "bad": 狼人胜利
        """
        alive_wolves = len(self.alive_wolves)
        alive_good = len(self.alive_good)
        
        # 狼人全死
        if alive_wolves == 0:
            return "good"
        
        # 检查屠边条件
        alive_villagers = [p for p in self.villagers if p.alive]
        alive_gods = [p for p in self.alive_good if p.role not in ("villager",)]
        
        # 村民全死或神职全死
        if len(alive_villagers) == 0 or len(alive_gods) == 0:
            return "bad"
        
        return None

    def print_table(self) -> None:
        """打印玩家信息表"""
        print("座位号 | 角色     | 阵营   | 状态")
        print("-" * 40)
        for p in sorted(self.players, key=lambda x: x.number):
            faction = "狼人" if p.is_wolf else "好人"
            status = "存活" if p.alive else "死亡"
            print(f"{p.number}      | {p.role_name:<6} | {faction:<4} | {status}")
