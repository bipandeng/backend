"""对话模块 Pydantic schemas。"""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ChatSendRequest(BaseModel):
    """发送消息请求(流式 /api/v1/chat/send)。

    支持群聊:character_ids 最多 3 个(多角色对话)
    """

    conversation_id: str | None = None
    scene_id: str
    character_ids: list[str] = Field(min_length=1, max_length=3)  # 群聊支持最多 3 个角色
    message: str = Field(min_length=1, max_length=2000)


class ConversationSummary(BaseModel):
    """对话列表响应(不含消息体)。"""

    id: UUID
    scene_id: UUID
    character_id: UUID
    character_ids: list[str] = Field(default_factory=list)
    mode: str
    started_at: datetime
    updated_at: datetime
    message_count: int = 0

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    """单条消息响应。"""

    id: UUID
    sender: str
    character_id: UUID | None
    text: str
    translation: str | None
    grammar_note: str | None
    timestamp: datetime

    class Config:
        from_attributes = True


class ConversationDetail(ConversationSummary):
    """对话详情(含消息列表)。"""

    messages: list[MessageResponse] = []
