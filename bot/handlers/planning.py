import json
from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from ai.planner import chat_with_planner
from bot.keyboards import confirm_plan_kb, main_menu, stop_planning_kb
from bot.states import PlanningStates
from database.models import PLATFORM_EMOJIS
from database import repository

router = Router()

INITIAL_PROMPT = (
    "Привет! Давай составим контент-план. "
    "Для начала — расскажи, какие социальные сети ты ведёшь? "
    "(Instagram, Telegram, YouTube, TikTok, Twitter/X, LinkedIn, ВКонтакте)"
)


@router.message(Command("plan"))
@router.message(F.text == "🎯 Планирование")
async def cmd_plan(message: Message, state: FSMContext):
    user = await repository.get_user_by_telegram_id(message.from_user.id)
    if not user:
        await message.answer("Сначала запусти /start")
        return

    ps = await repository.get_or_create_planning_session(user.id)
    messages = json.loads(ps.messages)

    if messages:
        await message.answer(
            "🎯 Продолжаем сессию планирования. Пиши — я слушаю!",
            reply_markup=stop_planning_kb(),
        )
    else:
        first_msg = [{"role": "assistant", "content": INITIAL_PROMPT}]
        await repository.update_planning_session(ps.id, first_msg)
        await message.answer(
            f"🎯 *Сессия планирования*\n\n{INITIAL_PROMPT}",
            parse_mode="Markdown",
            reply_markup=stop_planning_kb(),
        )

    await state.set_state(PlanningStates.in_session)
    await state.update_data(session_id=ps.id, pending_plan=None)


@router.message(PlanningStates.in_session, F.text)
async def handle_planning_message(message: Message, state: FSMContext):
    data = await state.get_data()
    user = await repository.get_user_by_telegram_id(message.from_user.id)
    ps = await repository.get_or_create_planning_session(user.id)
    messages = json.loads(ps.messages)

    await message.bot.send_chat_action(message.chat.id, "typing")

    try:
        clean_text, content_plan, updated_messages = await chat_with_planner(
            messages, message.text, user.timezone
        )
    except Exception:
        await message.answer("⚠️ Ошибка AI. Попробуй ещё раз или /help.")
        return

    await repository.update_planning_session(ps.id, updated_messages)

    if content_plan:
        await state.update_data(pending_plan=content_plan)

        plan_lines = ["📋 *Предлагаемый план:*\n"]
        for i, item in enumerate(content_plan, 1):
            emoji = PLATFORM_EMOJIS.get(item.get("platform", ""), "📌")
            try:
                deadline_str = datetime.fromisoformat(item["deadline"]).strftime("%d.%m %H:%M")
            except (KeyError, ValueError):
                deadline_str = "дедлайн не указан"
            plan_lines.append(f"{i}. {emoji} *{item['topic']}*")
            if item.get("description"):
                plan_lines.append(f"   _{item['description']}_")
            plan_lines.append(f"   📅 {deadline_str}\n")

        if clean_text:
            await message.answer(clean_text, reply_markup=stop_planning_kb())

        await message.answer(
            "\n".join(plan_lines),
            parse_mode="Markdown",
            reply_markup=confirm_plan_kb(len(content_plan)),
        )
    else:
        await message.answer(clean_text or "...", reply_markup=stop_planning_kb())


@router.callback_query(F.data == "confirm_plan")
async def cb_confirm_plan(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    pending_plan: list | None = data.get("pending_plan")

    if not pending_plan:
        await callback.answer("Нет плана для подтверждения", show_alert=True)
        return

    user = await repository.get_user_by_telegram_id(callback.from_user.id)
    created = 0
    for item in pending_plan:
        try:
            deadline = datetime.fromisoformat(item["deadline"])
            await repository.create_content_item(
                user_id=user.id,
                platform=item.get("platform", "instagram"),
                topic=item["topic"],
                description=item.get("description"),
                deadline=deadline,
            )
            created += 1
        except Exception:
            continue

    await state.update_data(pending_plan=None)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        f"✅ Готово! Добавлено в план: *{created} публикаций*.\n\n"
        "Буду напоминать о дедлайнах. Как опубликуешь — просто скинь ссылку 🔗",
        parse_mode="Markdown",
        reply_markup=stop_planning_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "cancel_plan")
async def cb_cancel_plan(callback: CallbackQuery, state: FSMContext):
    await state.update_data(pending_plan=None)
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "Отменил план. Продолжаем обсуждение или нажми «Завершить сессию».",
        reply_markup=stop_planning_kb(),
    )
    await callback.answer()


@router.callback_query(F.data == "stop_planning")
async def cb_stop_planning(callback: CallbackQuery, state: FSMContext):
    user = await repository.get_user_by_telegram_id(callback.from_user.id)
    ps = await repository.get_or_create_planning_session(user.id)
    await repository.close_planning_session(ps.id)

    await state.clear()
    await callback.message.edit_reply_markup(reply_markup=None)
    await callback.message.answer(
        "🏁 Сессия завершена.\n\nПосмотреть план: /content",
        reply_markup=main_menu(),
    )
    await callback.answer()
