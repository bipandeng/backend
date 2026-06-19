"""AI 服务业务逻辑(同步 + 流式) + StreamChunk SSE 模型。"""

import json
import re
import time
from collections.abc import AsyncIterator
from typing import Literal
from uuid import UUID, uuid4

from loguru import logger
from openai import AsyncOpenAI
from pydantic import BaseModel

from app.config import settings
from app.modules.ai.client import deepseek_client
from app.modules.ai.prompts import build_character_system_prompt
from app.modules.content.models import Character, Scene


# ---------- StreamChunk + SSE 序列化 ----------


class StreamChunk(BaseModel):
    """SSE 流式响应块(iOS 端按 type 区分 content / done)。"""

    type: Literal["content", "done"]
    content: str | None = None
    character_id: str | None = None
    message_id: str | None = None
    usage: dict | None = None
    duration_ms: int | None = None

    def to_sse_bytes(self) -> bytes:
        """序列化为 SSE 格式字节(event: chunk|done\\ndata: {...}\\n\\n)。"""
        data = json.dumps(self.model_dump(exclude_none=True), ensure_ascii=False)
        event_name = "chunk" if self.type == "content" else "done"
        return f"event: {event_name}\ndata: {data}\n\n".encode("utf-8")


# ---------- 响应解析 ----------


def _parse_json_response(content: str) -> dict:
    """解析 AI 返回的 JSON 内容,容忍 markdown 代码块包裹。"""
    content = re.sub(r"^```(?:json)?\s*", "", content.strip())
    content = re.sub(r"\s*```$", "", content)

    try:
        return json.loads(content)
    except json.JSONDecodeError:
        logger.warning(f"AI 返回非 JSON: {content[:200]}")
        return {
            "reply_en": content,
            "reply_zh": "",
            "grammar_note": "",
        }


# ---------- AIService ----------


class AIService:
    """AI 服务业务逻辑。

    提供同步 + 流式两种调用入口,共享 client 配置。
    异步 client 也延迟创建。
    """

    def __init__(self) -> None:
        self._sync_client = deepseek_client
        self._async_client: AsyncOpenAI | None = None
        self.model = settings.deepseek_model

    def _get_async_client(self) -> AsyncOpenAI:
        if self._async_client is None:
            self._async_client = AsyncOpenAI(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
            )
        return self._async_client

    def generate_sync(
        self,
        character: Character,
        scene: Scene,
        conversation_history: list[dict],
        user_message: str,
    ) -> dict:
        """同步生成 AI 回复(返回完整结果)。

        Returns:
            {"reply_en", "reply_zh", "grammar_note", "usage"}
        """
        messages = [
            {"role": "system", "content": build_character_system_prompt(character, scene)},
            *conversation_history,
            {"role": "user", "content": user_message},
        ]

        result = self._sync_client.chat(messages)
        parsed = _parse_json_response(result["content"])

        return {
            "reply_en": parsed.get("reply_en", ""),
            "reply_zh": parsed.get("reply_zh", ""),
            "grammar_note": parsed.get("grammar_note", ""),
            "usage": result["usage"],
        }

    async def generate_stream(
        self,
        character: Character,
        scene: Scene,
        conversation_history: list[dict],
        user_message: str,
        character_id: UUID,
    ) -> AsyncIterator[StreamChunk]:
        """流式生成 AI 回复,逐 chunk yield(最后 yield done)。"""
        messages = [
            {"role": "system", "content": build_character_system_prompt(character, scene)},
            *conversation_history,
            {"role": "user", "content": user_message},
        ]

        start = time.time()
        full_content = ""

        stream = await self._get_async_client().chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
            stream=True,
        )

        async for chunk in stream:
            if chunk.choices and chunk.choices[0].delta.content:
                text = chunk.choices[0].delta.content
                full_content += text
                yield StreamChunk(
                    type="content",
                    content=text,
                    character_id=str(character_id),
                )

        # 最终 done chunk
        duration_ms = int((time.time() - start) * 1000)
        yield StreamChunk(
            type="done",
            message_id=str(uuid4()),
            usage={
                "prompt_tokens": 0,  # streaming 模式 SDK 不返回 usage,估算
                "completion_tokens": len(full_content.split()),
            },
            duration_ms=duration_ms,
        )
