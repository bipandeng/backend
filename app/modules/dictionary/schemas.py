"""Dictionary 模块 schemas(查词响应)。"""

from typing import Literal

from pydantic import BaseModel, Field


class TranslationItem(BaseModel):
    """单词词性 + 释义。"""

    pos: str
    meaning: str


class ExampleItem(BaseModel):
    """单词例句(英文 + 中文)。"""

    en: str
    zh: str


class DictionaryEntry(BaseModel):
    """单词释义查询结果。"""

    word: str
    phonetic: str | None = None
    translations: list[TranslationItem] = Field(default_factory=list)
    examples: list[ExampleItem] = Field(default_factory=list)
    source: Literal["free_dictionary_api", "redis_cache", "llm_generated", "not_found"] = (
        "not_found"
    )
