"""对话路由 — /api/v1/chat/send (SSE) + /conversations CRUD。"""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import async_session_factory, get_session
from app.exceptions import AuthError
from app.modules.chat.models import Message
from app.modules.chat.schemas import (
    ChatSendRequest,
    ConversationDetail,
    ConversationSummary,
    MessageResponse,
)
from app.modules.chat.service import ChatService

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


@router.post("/send")
async def send_message(
    data: ChatSendRequest,
    user_id: Annotated[UUID, Depends(current_user_id)],
):
    """流式聊天。

    关键设计:StreamingResponse 内**独立打开一个新 session**,而不是用 Depends 注入的 session。
    否则 Depends 的 session 在 StreamingResponse 返回后会被 FastAPI 关闭,
    而生成器还在迭代,后续 commit 会报 "no active connection"。

    第一个 yield 是 (conv, characters, scene) 元组,后续 yield StreamChunk。
    """

    async def event_generator():
        # 独立 session 生命周期,只跟 generator 走
        async with async_session_factory() as session:
            svc = ChatService(session)
            gen = svc.send_message_stream(
                user_id=user_id,
                conversation_id=data.conversation_id,
                scene_id=data.scene_id,
                character_ids=data.character_ids,
                user_message=data.message,
            )
            try:
                first = await gen.__anext__()
                # first 是 (conv, characters, scene) 元组,丢弃
            except StopAsyncIteration:
                return
            except Exception as e:
                # 初始化阶段出错(场景/角色/对话加载失败)
                from loguru import logger

                logger.error(f"chat stream init error: {e}")
                return

            try:
                async for chunk in gen:
                    yield chunk.to_sse_bytes()
            except Exception as e:
                # 流式生成中途出错(DeepSeek 超时/中断)
                from loguru import logger

                logger.error(f"chat stream error: {e}")
                # 已 yield 的字节已发出,无法回滚;前端会看到内容截断
                return

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> list[ConversationSummary]:
    """用户对话列表(按更新时间倒序,带消息计数)。"""
    svc = ChatService(session)
    convs = await svc.list_conversations(user_id)

    summary: list[ConversationSummary] = []
    for conv in convs:
        count_result = await session.execute(
            select(func.count()).select_from(Message).where(Message.conversation_id == conv.id)
        )
        msg_count = count_result.scalar() or 0
        summary.append(
            ConversationSummary(
                id=conv.id,
                scene_id=conv.scene_id,
                character_id=conv.character_id,
                character_ids=[str(cid) for cid in (conv.character_ids or [])],
                mode=conv.mode,
                started_at=conv.started_at,
                updated_at=conv.updated_at,
                message_count=msg_count,
            )
        )
    return summary


@router.get("/conversations/{conv_id}", response_model=ConversationDetail)
async def get_conversation_detail(
    conv_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> ConversationDetail:
    """对话详情(含消息列表)。"""
    svc = ChatService(session)
    conv = await svc.get_conversation(conv_id, user_id)
    msgs = await svc.chat_repo.list_messages(conv.id)
    return ConversationDetail(
        id=conv.id,
        scene_id=conv.scene_id,
        character_id=conv.character_id,
        character_ids=[str(cid) for cid in (conv.character_ids or [])],
        mode=conv.mode,
        started_at=conv.started_at,
        updated_at=conv.updated_at,
        message_count=len(msgs),
        messages=[MessageResponse.model_validate(m) for m in msgs],
    )


@router.delete("/conversations/{conv_id}", status_code=204)
async def delete_conversation(
    conv_id: UUID,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> None:
    """删除对话。"""
    await ChatService(session).delete_conversation(conv_id, user_id)
