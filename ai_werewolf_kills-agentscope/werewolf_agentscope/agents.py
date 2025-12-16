# -*- coding: utf-8 -*-
"""狼人杀游戏 Agent 定义"""
import re
import sys
from pathlib import Path
from typing import Any, Optional

# 确保路径正确
_CURRENT_DIR = Path(__file__).resolve().parent
_REPO_ROOT = _CURRENT_DIR.parent
if str(_REPO_ROOT / "agentscope" / "src") not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT / "agentscope" / "src"))

from agentscope.agent import AgentBase
from agentscope.message import Msg

try:
    from .prompts import RolePrompts
except ImportError:
    from prompts import RolePrompts


class WerewolfPlayerAgent(AgentBase):
    """狼人杀玩家 Agent"""

    def __init__(
        self,
        name: str,
        role: str,
        number: int,
        model,
        plan: str = "自由发挥",
    ) -> None:
        """初始化玩家 Agent
        
        Args:
            name: 玩家名称
            role: 角色类型 (villager, prophet, witch, wolf, wolf_king, guard)
            number: 座位号 (1-12)
            model: 语言模型
            plan: 策略计划
        """
        super().__init__()
        
        self.name = name
        self.role = role
        self.number = number
        self.model = model
        self.plan = plan
        self.alive = True
        
        # 女巫特有属性
        self.has_antidote = True
        self.has_poison = True
        
        # 守卫特有属性
        self.last_protect = 0
        
        # 猎人特有属性
        self.can_hunt = True  # 是否还能发动技能
        
        # 历史消息
        self.history: list[dict] = []
        
        # 初始化系统提示词
        self._init_system_prompt()
        self._log_fn = None

    def set_logger(self, log_fn) -> None:
        self._log_fn = log_fn

    def _init_system_prompt(self) -> None:
        """初始化系统提示词"""
        role_config = self._get_role_config()
        
        sys_prompt = RolePrompts.BASE_PROMPT.format(
            number=self.number,
            role_name=role_config["role_name"],
            role_instruction=role_config["role_instruction"],
            suggestion=role_config["suggestion"],
            plan=self.plan,
        )
        
        self.history.append({"role": "system", "content": sys_prompt})

    def _get_role_config(self) -> dict:
        """获取角色配置"""
        role_map = {
            "villager": RolePrompts.VILLAGER,
            "prophet": RolePrompts.PROPHET,
            "witch": RolePrompts.WITCH,
            "wolf": RolePrompts.WOLF,
            "wolf_king": RolePrompts.WOLF_KING,
            "guard": RolePrompts.GUARD,
            "hunter": RolePrompts.HUNTER,
        }
        return role_map.get(self.role, RolePrompts.VILLAGER)

    @property
    def role_name(self) -> str:
        """获取角色中文名"""
        return self._get_role_config()["role_name"]

    @property
    def is_wolf(self) -> bool:
        """是否是狼人阵营"""
        return self.role in ("wolf", "wolf_king")

    async def observe(self, msg: Msg | list[Msg] | None) -> None:
        """接收消息但不回复"""
        if msg is None:
            return
        
        if isinstance(msg, list):
            for m in msg:
                self.history.append({"role": "user", "content": m.content if isinstance(m.content, str) else str(m.content)})
        else:
            content = msg.content if isinstance(msg.content, str) else str(msg.content)
            self.history.append({"role": "user", "content": content})

    async def reply(self, msg: Msg | None = None, **kwargs: Any) -> Msg:
        """生成回复"""
        if msg is not None:
            await self.observe(msg)
        
        text = ""  # 初始化 text 变量
        try:
            # 调用模型生成回复
            response = await self.model(messages=self.history, **kwargs)
            
            # 处理流式响应
            is_streaming = False
            try:
                if hasattr(response, '__aiter__'):
                    is_streaming = True
            except (KeyError, AttributeError):
                pass

            if is_streaming:
                text = ""
                async for chunk in response:
                    if chunk.content:
                        for block in chunk.content:
                            if block.get("type") == "text":
                                # 累积文本，而不是覆盖
                                text += block.get("text", "")
            else:
                # Check for thinking content in response
                thinking_content = ""
                if response.content:
                    for block in response.content:
                         if block.get("type") == "thinking":
                             thinking_content = block.get("thinking", "")
                         elif block.get("type") == "text":
                             text = block.get("text", "")
                
                # If thinking content exists, print it
                if thinking_content:
                     print(f"[{self.name} 思考]\n{thinking_content}\n")
                     if self._log_fn:
                         self._log_fn(f"[{self.name} 思考]\n{thinking_content}")
                elif text and text.startswith("{") and "}" in text:
                    # Try to extract thinking from text if it's in {thinking} format
                    import re
                    match = re.match(r"\{(.*?)\}\s*(.*)", text, re.DOTALL)
                    if match:
                        thinking_part = match.group(1)
                        remaining_text = match.group(2)
                        print(f"[{self.name} 思考]\n{thinking_part}\n")
                        if self._log_fn:
                            self._log_fn(f"[{self.name} 思考]\n{thinking_part}")
                        # We keep the full text as the response content, 
                        # or we could update text to remaining_text if we want to hide thinking from history
                        # But usually we just want to display it.

        except Exception as e:
            print(f"[错误] {self.name} 调用模型失败: {e}")
            text = f"[[{self.number}]]"  # 返回默认回复
        
        # 保存到历史
        self.history.append({"role": "assistant", "content": text})
        
        reply_msg = Msg(
            name=self.name,
            content=text,
            role="assistant",
        )
        await self.print(reply_msg)
        return reply_msg

    async def handle_interrupt(self, *args: Any, **kwargs: Any) -> Msg:
        """处理中断"""
        return Msg(name=self.name, content="", role="assistant")

    def extract_target(self, text: str) -> Optional[int]:
        """从回复中提取 [[...]] 中的目标编号"""
        match = re.search(r"\[\[\s*(\d+)\s*\]\]", text)
        if match:
            return int(match.group(1))
        return None

    def extract_content(self, text: str) -> Optional[str]:
        """从回复中提取 [[...]] 中的内容"""
        match = re.search(r"\[\[\s*(.+?)\s*\]\]", text, flags=re.S)
        if match:
            return match.group(1).strip()
        return None

    def kill(self) -> None:
        """玩家死亡"""
        self.alive = False

    def reset(self) -> None:
        """重置玩家状态"""
        self.alive = True
        self.has_antidote = True
        self.has_poison = True
        self.last_protect = 0
        self.history = []
        self._init_system_prompt()


class ModeratorAgent(AgentBase):
    """主持人 Agent - 负责游戏流程控制和消息广播"""

    def __init__(self) -> None:
        super().__init__()
        self.name = "主持人"

    async def observe(self, msg: Msg | list[Msg] | None) -> None:
        """主持人不需要观察消息"""
        pass

    async def reply(self, content: str = "", **kwargs: Any) -> Msg:
        """主持人发言"""
        msg = Msg(
            name=self.name,
            content=content,
            role="assistant",
        )
        await self.print(msg)
        return msg

    async def handle_interrupt(self, *args: Any, **kwargs: Any) -> Msg:
        """处理中断"""
        return Msg(name=self.name, content="", role="assistant")

    async def announce(self, content: str) -> Msg:
        """公告消息"""
        return await self.reply(content)
