# -*- coding: utf-8 -*-
"""结构化输出模型定义"""
from typing import Literal, Optional
from pydantic import BaseModel, Field


class TargetModel(BaseModel):
    """选择目标玩家的输出格式"""
    target: int = Field(description="目标玩家编号 (1-12)，0表示不选择")


class YesNoModel(BaseModel):
    """是/否选择的输出格式"""
    choice: Literal[0, 1] = Field(description="0表示否，1表示是")


class WitchPoisonModel(BaseModel):
    """女巫毒药使用的输出格式"""
    use_poison: bool = Field(description="是否使用毒药")
    target: Optional[int] = Field(default=None, description="毒药目标玩家编号")


class SpeechModel(BaseModel):
    """发言的输出格式"""
    speech: str = Field(description="发言内容")


class VoteModel(BaseModel):
    """投票的输出格式"""
    vote: int = Field(description="投票目标玩家编号，0表示弃票")


class WolfKingDeathModel(BaseModel):
    """狼王死亡时的输出格式"""
    kill: bool = Field(description="是否带走一名玩家")
    target: Optional[int] = Field(default=None, description="带走的玩家编号")


def get_vote_model(alive_players: list[int]):
    """根据存活玩家动态生成投票模型"""
    valid_targets = tuple([0] + alive_players)
    
    class DynamicVoteModel(BaseModel):
        vote: Literal[valid_targets] = Field(  # type: ignore
            description=f"投票目标玩家编号，可选: {alive_players}，0表示弃票"
        )
    
    return DynamicVoteModel


def get_target_model(alive_players: list[int], allow_zero: bool = True):
    """根据存活玩家动态生成目标选择模型"""
    if allow_zero:
        valid_targets = tuple([0] + alive_players)
    else:
        valid_targets = tuple(alive_players)
    
    class DynamicTargetModel(BaseModel):
        target: Literal[valid_targets] = Field(  # type: ignore
            description=f"目标玩家编号，可选: {valid_targets}"
        )
    
    return DynamicTargetModel
