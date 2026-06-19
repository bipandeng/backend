"""对话相关 SQLModel 模型。"""

from datetime import datetime
from app.core.datetime_utils import now_naive
from typing import Optional
from uuid import UUID, uuid4

from sqlmodel import Field, Relationship, SQLModel
from sqlalchemy.types import JSON


class Conversation(SQLModel, table=True):
    """对话主表。"""

    __tablename__ = "conversations"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    user_id: UUID = Field(foreign_key="users.id", index=True)
    scene_id: UUID = Field(index=True)
    character_id: UUID
    character_ids: list[UUID] = Field(
        default_factory=list, sa_type=JSON, nullable=False
    )
    participant_count: int = Field(default=1)
    mode: str = Field(default="1on1", max_length=20)

    started_at: datetime = Field(default_factory=now_naive)
    updated_at: datetime = Field(default_factory=now_naive)

    new_words_learned: int = Field(default=0)
    corrections_count: int = Field(default=0)
    is_active: bool = Field(default=True)

    messages: list["Message"] = Relationship(
        back_populates="conversation",
        sa_relationship_kwargs={
            "cascade": "all, delete-orphan",
            "order_by": "Message.timestamp",
        },
    )
    participants: list["ConversationParticipant"] = Relationship(
        back_populates="conversation",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class ConversationParticipant(SQLModel, table=True):
    """对话参与者表(MVP 1v1,V2 多人扩展)。"""

    __tablename__ = "conversation_participants"

    conversation_id: UUID = Field(
        foreign_key="conversations.id", primary_key=True
    )
    character_id: UUID = Field(primary_key=True)
    speaking_priority: int = Field(default=0)
    is_active: bool = Field(default=True)
    joined_at: datetime = Field(default_factory=now_naive)

    conversation: Optional[Conversation] = Relationship(back_populates="participants")


class Message(SQLModel, table=True):
    """消息表(对话中的 user / ai / system 消息)。"""

    __tablename__ = "messages"

    id: UUID = Field(default_factory=uuid4, primary_key=True)
    conversation_id: UUID = Field(foreign_key="conversations.id", index=True)
    sender: str = Field(max_length=10, index=True)  # 'user' | 'ai' | 'system'
    character_id: Optional[UUID] = Field(default=None)

    text: str
    translation: Optional[str] = Field(default=None)
    grammar_note: Optional[str] = Field(default=None)
    is_corrected: bool = Field(default=False)

    timestamp: datetime = Field(default_factory=now_naive, index=True)

    conversation: Optional[Conversation] = Relationship(back_populates="messages")