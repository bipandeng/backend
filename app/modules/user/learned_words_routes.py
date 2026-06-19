"""生词本路由(新需求:翻译+单词释义功能)。"""

from datetime import datetime, timedelta
from app.core.datetime_utils import now_naive
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_token
from app.database import get_session
from app.exceptions import AuthError
from app.modules.user.models import LearnedWord
from app.modules.user.schemas import LearnedWordCreate, LearnedWordResponse
from app.modules.user.service import UserService

router = APIRouter(prefix="/api/v1/me", tags=["me"])


async def current_user_id(
    authorization: Annotated[str | None, Header()] = None,
) -> UUID:
    if not authorization or not authorization.startswith("Bearer "):
        raise AuthError("缺少 Bearer token")
    token = authorization.removeprefix("Bearer ").strip()
    return decode_token(token, expected_type="access")


_DEDUP_WINDOW = timedelta(minutes=5)


@router.post(
    "/learned-words",
    response_model=LearnedWordResponse,
)
async def add_learned_word(
    data: LearnedWordCreate,
    response: Response,
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> LearnedWordResponse:
    """添加生词(5 分钟内重复同词静默返回原记录)。

    语义:
    - 首次插入:201 + mastery_level=0
    - 5 分钟内重复:200 + 原记录(mastery_level 不变)
    - 超过 5 分钟重复:200 + mastery_level 累加 5(最多 100) + learned_at 更新
    """
    threshold = now_naive() - _DEDUP_WINDOW
    result = await session.execute(
        select(LearnedWord)
        .where(LearnedWord.user_id == user_id)
        .where(LearnedWord.word == data.word)
        .order_by(LearnedWord.learned_at.desc())
        .limit(1)
    )
    existing = result.scalar_one_or_none()

    if existing:
        if existing.learned_at > threshold:
            # 5 分钟去重窗口内:静默返回
            response.status_code = status.HTTP_200_OK
            return LearnedWordResponse(
                id=existing.id,
                word=existing.word,
                translation=existing.translation,
                mastery_level=existing.mastery_level,
                learned_at=existing.learned_at,
            )

        # 超过窗口:累加 mastery_level
        existing.mastery_level = min(100, existing.mastery_level + 5)
        existing.learned_at = now_naive()
        if data.translation:
            existing.translation = data.translation
        await session.commit()
        await session.refresh(existing)

        response.status_code = status.HTTP_200_OK
        return LearnedWordResponse(
            id=existing.id,
            word=existing.word,
            translation=existing.translation,
            mastery_level=existing.mastery_level,
            learned_at=existing.learned_at,
        )

    # 首次插入
    word = LearnedWord(
        user_id=user_id,
        word=data.word,
        translation=data.translation,
        mastery_level=0,
    )
    session.add(word)
    await session.commit()
    await session.refresh(word)

    response.status_code = status.HTTP_201_CREATED
    return LearnedWordResponse(
        id=word.id,
        word=word.word,
        translation=word.translation,
        mastery_level=word.mastery_level,
        learned_at=word.learned_at,
    )


@router.post("/delete")
async def delete_account(
    user_id: Annotated[UUID, Depends(current_user_id)],
    session: AsyncSession = Depends(get_session),
) -> dict:
    """注销账号（软删除）。"""
    await UserService(session).delete_account(user_id)
    return {"message": "账号已注销"}