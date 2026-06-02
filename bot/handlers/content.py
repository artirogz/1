from datetime import datetime, timedelta

import pytz
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, Message

from bot.keyboards import content_item_kb, content_list_kb, main_menu
from database.models import ContentStatus, PLATFORM_EMOJIS, PLATFORM_NAMES, STATUS_EMOJIS
from database import repository
from database.models import ContentItem

router = Router()


def _fmt_item(item: ContentItem) -> str:
    emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
    platform_name = PLATFORM_NAMES.get(item.platform, item.platform)
    status_emoji = STATUS_EMOJIS.get(item.status, "")
    deadline_str = item.deadline.strftime("%d.%m.%Y %H:%M")

    lines = [
        f"{emoji} *{item.topic}* {status_emoji}",
        f"Платформа: {platform_name}",
        f"Дедлайн: {deadline_str}",
    ]
    if item.description:
        lines.append(f"Описание: _{item.description}_")
    if item.status == ContentStatus.PUBLISHED and item.published_url:
        lines.append(f"Ссылка: {item.published_url}")
    return "\n".join(lines)


@router.message(Command("content"))
@router.message(F.text == "📋 Контент-план")
async def cmd_content(message: Message):
    user = await repository.get_user_by_telegram_id(message.from_user.id)
    if not user:
        await message.answer("Сначала запусти /start")
        return

    items = await repository.get_user_content_items(user.id)
    if not items:
        await message.answer(
            "📋 Контент-план пуст.\n\nНажми *🎯 Планирование* чтобы составить план с помощью AI.",
            parse_mode="Markdown",
            reply_markup=main_menu(),
        )
        return

    planned = [i for i in items if i.status == ContentStatus.PLANNED]
    published = [i for i in items if i.status == ContentStatus.PUBLISHED]

    text = f"📋 *Контент-план* — {len(planned)} ожидают, {len(published)} опубликовано\n\nВыбери публикацию:"
    await message.answer(text, parse_mode="Markdown", reply_markup=content_list_kb(items))


@router.message(Command("today"))
@router.message(F.text == "📊 Сегодня")
async def cmd_today(message: Message):
    user = await repository.get_user_by_telegram_id(message.from_user.id)
    if not user:
        await message.answer("Сначала запусти /start")
        return

    tz = pytz.timezone(user.timezone)
    now_local = datetime.now(tz)
    today_start = now_local.replace(hour=0, minute=0, second=0).astimezone(pytz.utc).replace(tzinfo=None)
    today_end = now_local.replace(hour=23, minute=59, second=59).astimezone(pytz.utc).replace(tzinfo=None)

    items = await repository.get_user_content_items(user.id)
    today_items = [
        i for i in items
        if today_start <= i.deadline <= today_end
    ]
    overdue_items = [
        i for i in items
        if i.deadline < today_start and i.status == ContentStatus.PLANNED
    ]

    lines = [f"📊 *Сегодня, {now_local.strftime('%d.%m.%Y')}*\n"]

    if overdue_items:
        lines.append("🔴 *Просрочено:*")
        for item in overdue_items:
            emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
            lines.append(f"  {emoji} {item.topic} (до {item.deadline.strftime('%d.%m %H:%M')})")
        lines.append("")

    if today_items:
        lines.append("📅 *На сегодня:*")
        for item in today_items:
            emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
            status = "✅" if item.status == ContentStatus.PUBLISHED else "🗓"
            lines.append(f"  {status} {emoji} {item.topic}")
    else:
        lines.append("✨ На сегодня ничего не запланировано.")

    await message.answer("\n".join(lines), parse_mode="Markdown", reply_markup=main_menu())


@router.message(Command("week"))
@router.message(F.text == "📅 Неделя")
async def cmd_week(message: Message):
    user = await repository.get_user_by_telegram_id(message.from_user.id)
    if not user:
        await message.answer("Сначала запусти /start")
        return

    tz = pytz.timezone(user.timezone)
    now_utc = datetime.utcnow()
    week_end = now_utc + timedelta(days=7)

    items = await repository.get_user_content_items(user.id)
    week_items = [i for i in items if now_utc <= i.deadline <= week_end]

    if not week_items:
        await message.answer(
            "📅 На ближайшую неделю ничего не запланировано.\n\nНажми *🎯 Планирование*!",
            parse_mode="Markdown",
            reply_markup=main_menu(),
        )
        return

    lines = ["📅 *Контент на неделю:*\n"]
    current_day = None
    for item in week_items:
        local_dt = pytz.utc.localize(item.deadline).astimezone(tz)
        day_str = local_dt.strftime("%A, %d.%m")
        if day_str != current_day:
            current_day = day_str
            lines.append(f"\n*{day_str}*")
        emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
        status = "✅" if item.status == ContentStatus.PUBLISHED else "🗓"
        lines.append(f"  {status} {emoji} {item.topic} ({local_dt.strftime('%H:%M')})")

    await message.answer("\n".join(lines), parse_mode="Markdown", reply_markup=main_menu())


@router.callback_query(F.data.startswith("view:"))
async def cb_view_item(callback: CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    item = await repository.get_content_item(item_id)
    if not item:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    await callback.message.edit_text(
        _fmt_item(item),
        parse_mode="Markdown",
        reply_markup=content_item_kb(item),
    )
    await callback.answer()


@router.callback_query(F.data == "back_to_list")
async def cb_back_to_list(callback: CallbackQuery):
    user = await repository.get_user_by_telegram_id(callback.from_user.id)
    items = await repository.get_user_content_items(user.id)
    planned = [i for i in items if i.status == ContentStatus.PLANNED]
    published = [i for i in items if i.status == ContentStatus.PUBLISHED]
    text = f"📋 *Контент-план* — {len(planned)} ожидают, {len(published)} опубликовано\n\nВыбери публикацию:"
    await callback.message.edit_text(
        text, parse_mode="Markdown", reply_markup=content_list_kb(items)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("delete:"))
async def cb_delete_item(callback: CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    await repository.delete_content_item(item_id)
    await callback.message.edit_text("🗑 Удалено.")
    await callback.answer("Запись удалена")


@router.callback_query(F.data.startswith("publish:"))
async def cb_publish_item(callback: CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    await callback.message.edit_text(
        "🔗 Отправь мне ссылку на опубликованный пост и я отмечу его как выполненный."
    )
    await callback.answer()
