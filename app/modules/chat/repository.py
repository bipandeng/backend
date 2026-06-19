"""对话数据访问层。"""

from datetime import datetime
from app.core.datetime_utils import now_naive
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.chat.models import Conversation, ConversationParticipant, Message


class ChatRepository:
    """对话表 CRUD。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_conversation(
        self,
        user_id: UUID,
        scene_id: UUID,
        character_id: UUID,
        character_ids: list[UUID] | None = None,
    ) -> Conversation:
        """创建新对话 + 默认 1v1 参与者。"""
        conv = Conversation(
            user_id=user_id,
            scene_id=scene_id,
            character_id=character_id,
            character_ids=character_ids or [character_id],
        )
        self.session.add(conv)
        await self.session.flush()

        participant = ConversationParticipant(
            conversation_id=conv.id,
            character_id=character_id,
            speaking_priority=0,
        )
        self.session.add(participant)
        await self.session.commit()
        await self.session.refresh(conv)
        return conv

    async def get_conversation(self, conv_id: UUID, user_id: UUID) -> Conversation | None:
        """获取对话(验证归属)。"""
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.id == conv_id, Conversation.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_conversations(
        self,
        user_id: UUID,
        limit: int = 50,
    ) -> list[Conversation]:
        """用户对话列表(按更新时间倒序)。"""
        result = await self.session.execute(
            select(Conversation)
            .where(Conversation.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    async def delete_conversation(self, conv: Conversation) -> None:
        """删除对话(级联删除 messages / participants)。"""
        await self.session.delete(conv)
        await self.session.commit()

    async def add_message(
        self,
        conversation_id: UUID,
        sender: str,
        text: str,
        character_id: UUID | None = None,
        translation: str | None = None,
        grammar_note: str | None = None,
    ) -> Message:
        """添加消息。"""
        msg = Message(
            conversation_id=conversation_id,
            sender=sender,
            text=text,
            character_id=character_id,
            translation=translation,
            grammar_note=grammar_note,
        )
        self.session.add(msg)
        await self.session.commit()
        await self.session.refresh(msg)
        return msg

    async def list_messages(self, conversation_id: UUID) -> list[Message]:
        """对话的全部消息(按时间正序)。"""
        result = await self.session.execute(
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.timestamp)
        )
        return list(result.scalars().all())

    async def touch_conversation(self, conv: Conversation) -> None:
        """更新对话的 updated_at。"""
        conv.updated_at = now_naive()
        await self.session.commit()
        await self.session.refresh(conv)