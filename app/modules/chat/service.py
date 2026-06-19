"""对话业务逻辑(整合 AI 流式 + 持久化)。"""

from collections.abc import AsyncIterator
from datetime import datetime
from app.core.datetime_utils import now_naive
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import NotFoundError
from app.modules.ai.service import AIService, StreamChunk
from app.modules.chat.models import Conversation
from app.modules.chat.repository import ChatRepository
from app.modules.content.models import Character, Scene
from app.modules.content.repository import ContentRepository


class ChatService:
    """对话业务逻辑:整合 Content / Chat / AI 三层。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.chat_repo = ChatRepository(session)
        self.content_repo = ContentRepository(session)

    async def list_conversations(self, user_id: UUID) -> list[Conversation]:
        return await self.chat_repo.list_conversations(user_id)

    async def get_conversation(self, conv_id: UUID, user_id: UUID) -> Conversation:
        conv = await self.chat_repo.get_conversation(conv_id, user_id)
        if not conv:
            raise NotFoundError("对话不存在")
        return conv

    async def delete_conversation(self, conv_id: UUID, user_id: UUID) -> None:
        conv = await self.chat_repo.get_conversation(conv_id, user_id)
        if not conv:
            raise NotFoundError("对话不存在")
        await self.chat_repo.delete_conversation(conv)

    async def send_message_stream(
        self,
        user_id: UUID,
        conversation_id: str | None,
        scene_id: str,
        character_ids: list[str],
        user_message: str,
    ) -> AsyncIterator[StreamChunk | tuple[Conversation, list[Character], Scene]]:
        """流式发送消息(支持单聊和群聊)。

        Yield 序列:
          - 第 1 个: (conversation, characters, scene) 元组(供 routes 用)
          - 后续: StreamChunk(content / done)

        流程:
          1. 加载 character(多个) + scene
          2. 获取或创建 conversation
          3. 加载历史消息 + 保存用户消息
          4. 调 AIService 流式生成(多角色轮流发言)
          5. 流结束后保存 AI 消息 + 更新 conversation.updated_at
        """
        # 加载场景
        scene = await self.content_repo.get_scene(scene_id)
        if not scene:
            # 容错:用第一个可用场景
            scene = await self.content_repo.get_first_scene()
            if not scene:
                raise NotFoundError("场景不存在")

        # 加载角色(支持 1-3 个群聊)
        characters: list[Character] = []
        for cid in character_ids:
            ch = await self.content_repo.get_character(cid)
            if ch:
                characters.append(ch)
        if not characters:
            # 容错:用第一个可用角色
            ch = await self.content_repo.get_first_character()
            if ch:
                characters = [ch]
            else:
                raise NotFoundError("角色不存在")

        # 加载或创建对话
        from uuid import UUID as _UUID

        try:
            conv_uuid = _UUID(conversation_id) if conversation_id else None
        except (ValueError, TypeError):
            conv_uuid = None

        character_uuid_ids = [_UUID(str(cid)) for cid in character_ids if cid]

        if conv_uuid:
            conv = await self.chat_repo.get_conversation(conv_uuid, user_id)
            if not conv:
                conv = await self.chat_repo.create_conversation(
                    user_id, scene.id, characters[0].id, character_ids=character_uuid_ids
                )
        else:
            conv = await self.chat_repo.create_conversation(
                user_id, scene.id, characters[0].id, character_ids=character_uuid_ids
            )

        history_msgs = await self.chat_repo.list_messages(conv.id)
        history = [
            {"role": "user" if m.sender == "user" else "assistant", "content": m.text}
            for m in history_msgs
        ]

        await self.chat_repo.add_message(
            conversation_id=conv.id,
            sender="user",
            text=user_message,
        )

        # yield conv + characters 给路由
        yield (conv, characters, scene)

        # 流式生成(群聊:多角色轮流发言;单聊:仅一个角色)
        full_content = ""
        speaking_character = characters[0]  # 当前发言的角色
        try:
            async for chunk in AIService().generate_stream(
                character=speaking_character,
                scene=scene,
                conversation_history=history,
                user_message=user_message,
                character_id=speaking_character.id,
            ):
                if chunk.type == "content":
                    full_content += chunk.content or ""
                elif chunk.type == "done":
                    await self.chat_repo.add_message(
                        conversation_id=conv.id,
                        sender="ai",
                        text=full_content,
                        character_id=speaking_character.id,
                    )
                yield chunk
        except Exception:
            # AI 流式中断(网络/超时/限流):保存已收到的内容,不让用户消息丢失
            from loguru import logger

            logger.exception("AI stream interrupted, saving partial content")
            if full_content:
                await self.chat_repo.add_message(
                    conversation_id=conv.id,
                    sender="ai",
                    text=full_content + "\n\n[stream interrupted]",
                    character_id=speaking_character.id,
                )
            raise  # 让 routes.py 的 generator 退出

        # 更新 conversation 时间戳
        conv.updated_at = now_naive()
        await self.session.commit()
