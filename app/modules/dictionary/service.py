"""查词服务:Redis 缓存 → Free Dictionary API → fallback None。"""

import json

import httpx
import redis.asyncio as redis_async
from loguru import logger

from app.config import settings
from app.modules.dictionary.schemas import (
    DictionaryEntry,
    ExampleItem,
    TranslationItem,
)

_redis: redis_async.Redis | None = None


def _get_redis() -> redis_async.Redis:
    global _redis
    if _redis is None:
        _redis = redis_async.from_url(settings.redis_url, decode_responses=True)
    return _redis


CACHE_TTL_SECONDS = 7 * 24 * 3600  # 7 天


async def lookup(word: str, target_lang: str = "zh-Hans") -> DictionaryEntry | None:
    """查词主入口。

    流程:
      1. 查 Redis(命中直接返回 + source=redis_cache)
      2. 调 Free Dictionary API(英文 → 转中文释义 M1 占位)
      3. 写入 Redis TTL 7 天
      4. 全部失败返回 None
    """
    word = word.strip().lower()
    if not word:
        return None

    cache_key = f"dict:{word}:{target_lang}"

    # 1. Redis 缓存
    try:
        cached = await _get_redis().get(cache_key)
        if cached:
            logger.info(f"dict cache hit: {word}")
            data = json.loads(cached)
            data["source"] = "redis_cache"
            return DictionaryEntry(**data)
    except Exception as e:
        logger.warning(f"Redis 读失败,fallback: {e}")

    # 2. Free Dictionary API
    entry = await _fetch_from_free_dict(word)
    if entry:
        # 3. 写缓存
        try:
            await _get_redis().setex(
                cache_key,
                CACHE_TTL_SECONDS,
                entry.model_dump_json(),
            )
        except Exception as e:
            logger.warning(f"Redis 写失败: {e}")
        return entry

    return None


async def _fetch_from_free_dict(word: str) -> DictionaryEntry | None:
    """调用 Free Dictionary API(返回英文释义)。"""
    url = f"{settings.free_dict_base_url}/{word}"
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            if response.status_code != 200:
                logger.info(f"Free Dict 未找到: {word} (status={response.status_code})")
                return None

            data = response.json()
            if not data:
                return None

            first = data[0]

            # 音标
            phonetic = first.get("phonetic") or ""
            if not phonetic and first.get("phonetics"):
                phonetic = next(
                    (p["text"] for p in first["phonetics"] if p.get("text")),
                    "",
                )

            # 翻译条目
            translations: list[TranslationItem] = []
            for meaning in first.get("meanings", []):
                pos = meaning.get("partOfSpeech", "")
                for defn in meaning.get("definitions", []):
                    translations.append(
                        TranslationItem(pos=pos, meaning=defn.get("definition", ""))
                    )

            # 例句(英文,M1 中文翻译留空,后续 LLM 阶段补)
            examples: list[ExampleItem] = []
            for meaning in first.get("meanings", []):
                for defn in meaning.get("definitions", []):
                    if ex := defn.get("example"):
                        examples.append(ExampleItem(en=ex, zh=""))

            return DictionaryEntry(
                word=word,
                phonetic=phonetic,
                translations=translations,
                examples=examples,
                source="free_dictionary_api",
            )
    except Exception as e:
        logger.error(f"Free Dict 调用失败: {e}")
        return None
