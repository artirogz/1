from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from bot.keyboards import main_menu
from database.repository import get_or_create_user

router = Router()

WELCOME_TEXT = """👋 Привет, {name}!

Я твой личный SMM-ассистент. Помогу спланировать контент и буду напоминать о дедлайнах.

Как это работает:
🎯 *Планирование* — открываю сессию с AI, вместе составляем контент-план
📋 *Контент-план* — список всех запланированных публикаций
📊 *Сегодня / Неделя* — что нужно сделать прямо сейчас
🔔 *Напоминания* — пушу тебя до тех пор, пока не скинешь ссылку на пост

Готов? Жми *🎯 Планирование* и поехали!"""

HELP_TEXT = """📖 Команды:

/plan — начать сессию планирования с AI
/content — весь контент-план
/today — что запланировано на сегодня
/week — план на неделю
/help — эта справка

Чтобы отметить пост опубликованным — просто отправь мне ссылку на него 🔗"""


@router.message(Command("start"))
async def cmd_start(message: Message):
    user = message.from_user
    await get_or_create_user(
        telegram_id=user.id,
        username=user.username,
        first_name=user.first_name or "друг",
    )
    await message.answer(
        WELCOME_TEXT.format(name=user.first_name or "друг"),
        parse_mode="Markdown",
        reply_markup=main_menu(),
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(HELP_TEXT, reply_markup=main_menu())
