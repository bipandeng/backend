"""DeepSeek API 客户端(OpenAI 兼容 SDK)。

延迟初始化:模块加载时不创建 client,避免没有 API key 时启动失败。
首次调用时初始化。
"""

from openai import OpenAI

from app.config import settings


class DeepSeekClient:
    """DeepSeek 同步 + 异步聊天客户端封装。

    DeepSeek API 兼容 OpenAI Chat Completions 接口,通过 base_url 切换即可。
    """

    def __init__(self) -> None:
        self._client: OpenAI | None = None
        self.model = settings.deepseek_model

    def _get_client(self) -> OpenAI:
        """延迟创建 client,首次调用时初始化。"""
        if self._client is None:
            self._client = OpenAI(
                api_key=settings.deepseek_api_key,
                base_url=settings.deepseek_base_url,
            )
        return self._client

    @property
    def raw_client(self) -> OpenAI:
        return self._get_client()

    def chat(
        self,
        messages: list[dict],
        temperature: float = 0.7,
        max_tokens: int = 1024,
    ) -> dict:
        """同步聊天调用。

        Args:
            messages: [{"role": "system|user|assistant", "content": "..."}, ...]
            temperature: 0-1
            max_tokens: 最大输出 token 数

        Returns:
            {"content": str, "usage": {"prompt_tokens": int, "completion_tokens": int}}
        """
        client = self._get_client()
        response = client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )

        choice = response.choices[0]
        return {
            "content": choice.message.content or "",
            "usage": {
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
            },
        }


deepseek_client = DeepSeekClient()
