import json
import re
from datetime import datetime
from typing import Optional

import anthropic

from config import config

client = anthropic.AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """Ты — экспертный SMM-планировщик контента, личный ассистент по контент-маркетингу.

Твоя задача: помогать пользователю планировать контент-календарь для социальных сетей.

Стратегия сессии:
1. Спроси, какие платформы использует пользователь: Instagram, Telegram, YouTube, TikTok, Twitter/X, LinkedIn, ВКонтакте
2. Уточни нишу/тематику и целевую аудиторию
3. Спроси о желаемой частоте публикаций
4. Предложи конкретные темы постов с дедлайнами, учитывая лучшее время для каждой платформы

Когда накопишь достаточно информации — выведи план в формате:
<CONTENT_PLAN>
[{{"platform": "instagram", "topic": "Название поста", "description": "Формат (reels/карусель/сторис) и ключевая идея", "deadline": "YYYY-MM-DDTHH:MM:SS"}}]
</CONTENT_PLAN>

Допустимые значения platform: instagram, telegram, youtube, tiktok, twitter, linkedin, vk

После вывода плана спроси: «Подтверждаем этот план?»

Всегда общайся на русском. Предлагай конкретные, актуальные идеи.

Текущая дата: {current_date}
Часовой пояс пользователя: {timezone}"""


async def chat_with_planner(
    messages: list[dict],
    user_message: str,
    timezone: str = "Europe/Moscow",
) -> tuple[str, Optional[list[dict]], list[dict]]:
    """
    Send a user message to the AI planner.
    Returns (clean_response_text, parsed_content_plan_or_None, updated_messages).
    """
    updated = messages + [{"role": "user", "content": user_message}]

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=2048,
        system=SYSTEM_PROMPT.format(
            current_date=datetime.now().strftime("%Y-%m-%d, %A"),
            timezone=timezone,
        ),
        messages=updated,
    )

    assistant_text: str = response.content[0].text
    updated.append({"role": "assistant", "content": assistant_text})

    content_plan = _parse_content_plan(assistant_text)
    clean_text = re.sub(r"<CONTENT_PLAN>.*?</CONTENT_PLAN>", "", assistant_text, flags=re.DOTALL).strip()

    return clean_text, content_plan, updated


def _parse_content_plan(text: str) -> Optional[list[dict]]:
    match = re.search(r"<CONTENT_PLAN>(.*?)</CONTENT_PLAN>", text, re.DOTALL)
    if not match:
        return None
    try:
        plan = json.loads(match.group(1).strip())
        return plan if isinstance(plan, list) and plan else None
    except (json.JSONDecodeError, ValueError):
        return None
