"""查词路由 — /api/v1/dictionary/lookup/{word}。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.modules.dictionary.schemas import DictionaryEntry
from app.modules.dictionary.service import lookup

router = APIRouter(prefix="/api/v1/dictionary", tags=["dictionary"])


@router.get("/lookup/{word}", response_model=DictionaryEntry)
async def lookup_word(
    word: str,
    lang: Annotated[str, Query(description="目标语言,如 zh-Hans")] = "zh-Hans",
    context: Annotated[str | None, Query(description="上下文句子(可选)")] = None,
    session: AsyncSession = Depends(get_session),  # 保留占位用于将来扩展
) -> DictionaryEntry:
    """查单词释义(无需认证,公开接口)。

    Returns:
        DictionaryEntry: 命中时含完整字段;未命中 source=not_found,其他字段为空。
    """
    _ = session  # 占位,未来可能基于用户偏好扩展
    _ = context  # M1 未使用,M2 LLM 上下文用
    entry = await lookup(word, target_lang=lang)
    if not entry:
        return DictionaryEntry(word=word, source="not_found")
    return entry
