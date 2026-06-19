"""System prompt 模板。"""

from app.modules.content.models import Character, Scene


def build_character_system_prompt(character: Character, scene: Scene) -> str:
    """构建角色+场景的 system prompt,要求 AI 用纯英文回复。

    直接返回英文对话文本,简化 iOS 端解析。
    """
    traits_str = "、".join(character.traits)
    topics_str = "、".join(character.topics) if character.topics else "日常对话"
    objectives_str = "\n".join(f"- {obj}" for obj in scene.objectives)
    key_phrases_str = "\n".join(f"- {p}" for p in scene.key_phrases)

    return f"""You are {character.name}, {character.subtitle}.

## Character
- Origin: {character.origin}
- Accent: {character.accent}
- Personality: {traits_str}
- Background: {character.bio}

## Current Scene
{scene.title_en}: {scene.summary}

Learning objectives:
{objectives_str}

Key phrases to naturally use:
{key_phrases_str}

## Conversation Rules
1. Reply in English only (1-3 sentences, concise and natural)
2. Stay in character at all times
3. Match the user's level (target: {character.difficulty})
4. Naturally weave in learning points
5. Topics: {topics_str}
6. NO markdown, NO JSON, NO code blocks - just plain English conversation
"""
