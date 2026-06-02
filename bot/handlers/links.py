import re

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from bot.keyboards import link_assignment_kb, main_menu
from database.models import ContentStatus, PLATFORM_EMOJIS
from database import repository

router = Router()

URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)

# Store pending link per user in FSM data via a simple in-memory dict
# (works fine for single-instance prototype)
_pending_links: dict[int, str] = {}


def _extract_url(text: str) -> str | None:
    match = URL_RE.search(text)
    return match.group(0) if match else None


@router.message(F.text.regexp(r"https?://"))
async def handle_possible_link(message: Message, state: FSMContext):
    """Catch messages with URLs (planning router is registered first and intercepts URLs in planning state)."""
    url = _extract_url(message.text)
    if not url:
        return

    user = await repository.get_user_by_telegram_id(message.from_user.id)
    if not user:
        return

    items = await repository.get_user_content_items(user.id, status=ContentStatus.PLANNED)
    if not items:
        await message.answer(
            "✅ Ссылка получена, но в плане нет невыполненных записей.",
            reply_markup=main_menu(),
        )
        return

    _pending_links[message.from_user.id] = url

    await message.answer(
        f"🔗 Получил ссылку: `{url}`\n\nК какой публикации она относится?",
        parse_mode="Markdown",
        reply_markup=link_assignment_kb(items),
    )


@router.callback_query(F.data.startswith("assign:"))
async def cb_assign_link(callback: CallbackQuery):
    item_id = int(callback.data.split(":")[1])
    url = _pending_links.pop(callback.from_user.id, None)

    if not url:
        await callback.answer("Ссылка потерялась, отправь ещё раз", show_alert=True)
        return

    item = await repository.mark_content_published(item_id, url)
    if not item:
        await callback.answer("Запись не найдена", show_alert=True)
        return

    emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
    await callback.message.edit_text(
        f"🎉 Отлично! Публикация отмечена как выполненная:\n\n"
        f"{emoji} *{item.topic}*\n"
        f"Ссылка: {url}",
        parse_mode="Markdown",
        reply_markup=None,
    )
    await callback.answer("Готово!")


@router.callback_query(F.data == "ignore_link")
async def cb_ignore_link(callback: CallbackQuery):
    _pending_links.pop(callback.from_user.id, None)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.answer("Окей, проигнорировал")
