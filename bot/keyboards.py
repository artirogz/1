from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from database.models import ContentItem, ContentStatus, PLATFORM_EMOJIS, STATUS_EMOJIS


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📋 Контент-план"), KeyboardButton(text="📊 Сегодня")],
            [KeyboardButton(text="🎯 Планирование"), KeyboardButton(text="📅 Неделя")],
        ],
        resize_keyboard=True,
    )


def content_list_kb(items: list[ContentItem]) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
        status_emoji = STATUS_EMOJIS.get(item.status, "")
        label = f"{emoji} {item.topic[:35]}{status_emoji}"
        rows.append([InlineKeyboardButton(text=label, callback_data=f"view:{item.id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def content_item_kb(item: ContentItem) -> InlineKeyboardMarkup:
    rows = []
    if item.status == ContentStatus.PLANNED:
        rows.append(
            [InlineKeyboardButton(text="✅ Опубликовано", callback_data=f"publish:{item.id}")]
        )
    rows.append(
        [
            InlineKeyboardButton(text="🗑 Удалить", callback_data=f"delete:{item.id}"),
            InlineKeyboardButton(text="◀️ Назад", callback_data="back_to_list"),
        ]
    )
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_plan_kb(count: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"✅ Добавить в план ({count} шт.)", callback_data="confirm_plan"
                ),
                InlineKeyboardButton(text="❌ Отменить", callback_data="cancel_plan"),
            ]
        ]
    )


def stop_planning_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="🏁 Завершить сессию", callback_data="stop_planning")]
        ]
    )


def link_assignment_kb(items: list[ContentItem]) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
        rows.append(
            [
                InlineKeyboardButton(
                    text=f"{emoji} {item.topic[:45]}", callback_data=f"assign:{item.id}"
                )
            ]
        )
    rows.append([InlineKeyboardButton(text="🚫 Это не контент", callback_data="ignore_link")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
