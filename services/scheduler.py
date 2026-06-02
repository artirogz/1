import logging
from datetime import datetime, timedelta

import pytz
from aiogram import Bot
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

from config import config
from database.models import ContentStatus, PLATFORM_EMOJIS
from database.repository import (
    get_all_users,
    get_items_for_reminder,
    get_user_content_items,
    update_reminder_sent,
)

logger = logging.getLogger(__name__)
_scheduler = AsyncIOScheduler()


async def _check_reminders(bot: Bot):
    pairs = await get_items_for_reminder()
    for item, user in pairs:
        now_utc = datetime.utcnow()
        is_upcoming = item.deadline > now_utc

        try:
            emoji = PLATFORM_EMOJIS.get(item.platform, "📌")
            tz = pytz.timezone(user.timezone)
            deadline_local = pytz.utc.localize(item.deadline).astimezone(tz)
            deadline_str = deadline_local.strftime("%d.%m.%Y %H:%M")

            if is_upcoming:
                text = (
                    f"⏰ *Напоминание!*\n\n"
                    f"{emoji} *{item.topic}*\n"
                    f"Дедлайн: {deadline_str}\n\n"
                    f"Осталось меньше 24 часов. Готовь материал!\n\n"
                    f"Как опубликуешь — скинь мне ссылку 🔗"
                )
            else:
                overdue_hours = int((now_utc - item.deadline).total_seconds() / 3600)
                text = (
                    f"🔴 *Просрочено!*\n\n"
                    f"{emoji} *{item.topic}*\n"
                    f"Дедлайн был: {deadline_str} (просрочено на {overdue_hours} ч.)\n\n"
                    f"Опубликуй и скинь мне ссылку чтобы я перестал напоминать 🔗"
                )

            await bot.send_message(user.telegram_id, text, parse_mode="Markdown")
            await update_reminder_sent(item.id, is_upcoming=is_upcoming)
        except Exception as e:
            logger.warning("Could not send reminder to user %s: %s", user.telegram_id, e)


async def _send_daily_digest(bot: Bot):
    users = await get_all_users()
    now_utc = datetime.utcnow()
    today_end = now_utc + timedelta(days=1)

    for user in users:
        try:
            tz = pytz.timezone(user.timezone)
            now_local = datetime.now(tz)

            items = await get_user_content_items(user.id, status=ContentStatus.PLANNED)
            today_items = [
                i for i in items if i.deadline <= today_end
            ]
            if not today_items and not items:
                continue

            overdue = [i for i in items if i.deadline < now_utc]
            upcoming_today = [
                i for i in items
                if now_utc <= i.deadline <= today_end
            ]

            lines = [f"☀️ *Доброе утро! Контент на сегодня:*\n"]

            if overdue:
                lines.append(f"🔴 *Просрочено ({len(overdue)}):*")
                for i in overdue[:5]:
                    emoji = PLATFORM_EMOJIS.get(i.platform, "📌")
                    lines.append(f"  {emoji} {i.topic}")
                lines.append("")

            if upcoming_today:
                lines.append(f"📅 *Дедлайн сегодня ({len(upcoming_today)}):*")
                for i in upcoming_today:
                    emoji = PLATFORM_EMOJIS.get(i.platform, "📌")
                    local_dt = pytz.utc.localize(i.deadline).astimezone(tz)
                    lines.append(f"  {emoji} {i.topic} ({local_dt.strftime('%H:%M')})")
            else:
                lines.append("✨ На сегодня ничего не запланировано. Хороший день!")

            await bot.send_message(user.telegram_id, "\n".join(lines), parse_mode="Markdown")
        except Exception as e:
            logger.warning("Could not send digest to user %s: %s", user.telegram_id, e)


async def start_scheduler(bot: Bot):
    _scheduler.add_job(
        _check_reminders,
        trigger=IntervalTrigger(minutes=config.REMINDER_CHECK_INTERVAL_MINUTES),
        args=[bot],
        id="reminders",
        replace_existing=True,
    )
    _scheduler.add_job(
        _send_daily_digest,
        trigger=CronTrigger(hour=9, minute=0, timezone="Europe/Moscow"),
        args=[bot],
        id="daily_digest",
        replace_existing=True,
    )
    _scheduler.start()
    logger.info("Scheduler started: reminders every %d min, digest at 09:00 MSK", config.REMINDER_CHECK_INTERVAL_MINUTES)
