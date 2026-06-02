import json
import os
from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config import config
from database.models import Base, ContentItem, ContentStatus, PlanningSession, User

os.makedirs("data", exist_ok=True)
engine = create_async_engine(config.DATABASE_URL, echo=False)
async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_or_create_user(telegram_id: int, username: Optional[str], first_name: str) -> User:
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        user = result.scalar_one_or_none()
        if not user:
            user = User(telegram_id=telegram_id, username=username, first_name=first_name)
            session.add(user)
            await session.commit()
            await session.refresh(user)
        return user


async def get_user_by_telegram_id(telegram_id: int) -> Optional[User]:
    async with async_session_factory() as session:
        result = await session.execute(select(User).where(User.telegram_id == telegram_id))
        return result.scalar_one_or_none()


async def create_content_item(
    user_id: int,
    platform: str,
    topic: str,
    description: Optional[str],
    deadline: datetime,
) -> ContentItem:
    async with async_session_factory() as session:
        item = ContentItem(
            user_id=user_id,
            platform=platform,
            topic=topic,
            description=description,
            deadline=deadline,
        )
        session.add(item)
        await session.commit()
        await session.refresh(item)
        return item


async def get_user_content_items(user_id: int, status: Optional[str] = None) -> list[ContentItem]:
    async with async_session_factory() as session:
        query = select(ContentItem).where(ContentItem.user_id == user_id)
        if status:
            query = query.where(ContentItem.status == status)
        query = query.order_by(ContentItem.deadline)
        result = await session.execute(query)
        return list(result.scalars().all())


async def get_content_item(item_id: int) -> Optional[ContentItem]:
    async with async_session_factory() as session:
        result = await session.execute(select(ContentItem).where(ContentItem.id == item_id))
        return result.scalar_one_or_none()


async def mark_content_published(item_id: int, url: str) -> Optional[ContentItem]:
    async with async_session_factory() as session:
        result = await session.execute(select(ContentItem).where(ContentItem.id == item_id))
        item = result.scalar_one_or_none()
        if not item:
            return None
        item.status = ContentStatus.PUBLISHED
        item.published_url = url
        item.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(item)
        return item


async def delete_content_item(item_id: int):
    async with async_session_factory() as session:
        result = await session.execute(select(ContentItem).where(ContentItem.id == item_id))
        item = result.scalar_one_or_none()
        if item:
            await session.delete(item)
            await session.commit()


async def get_items_for_reminder() -> list[tuple[ContentItem, User]]:
    """Items needing push: overdue every 3 h, or upcoming within 24 h (once)."""
    async with async_session_factory() as session:
        now = datetime.utcnow()
        overdue_threshold = now - timedelta(hours=config.OVERDUE_REMINDER_COOLDOWN_HOURS)
        upcoming_deadline = now + timedelta(hours=config.UPCOMING_REMINDER_WINDOW_HOURS)

        overdue_q = (
            select(ContentItem, User)
            .join(User, ContentItem.user_id == User.id)
            .where(
                and_(
                    ContentItem.status == ContentStatus.PLANNED,
                    ContentItem.deadline < now,
                    or_(
                        ContentItem.last_reminder_at.is_(None),
                        ContentItem.last_reminder_at < overdue_threshold,
                    ),
                )
            )
        )
        upcoming_q = (
            select(ContentItem, User)
            .join(User, ContentItem.user_id == User.id)
            .where(
                and_(
                    ContentItem.status == ContentStatus.PLANNED,
                    ContentItem.deadline > now,
                    ContentItem.deadline <= upcoming_deadline,
                    ContentItem.upcoming_reminder_sent == False,
                )
            )
        )

        overdue = list((await session.execute(overdue_q)).all())
        upcoming = list((await session.execute(upcoming_q)).all())
        return overdue + upcoming


async def update_reminder_sent(item_id: int, is_upcoming: bool = False):
    async with async_session_factory() as session:
        result = await session.execute(select(ContentItem).where(ContentItem.id == item_id))
        item = result.scalar_one_or_none()
        if item:
            item.last_reminder_at = datetime.utcnow()
            if is_upcoming:
                item.upcoming_reminder_sent = True
            await session.commit()


async def get_or_create_planning_session(user_id: int) -> PlanningSession:
    async with async_session_factory() as session:
        result = await session.execute(
            select(PlanningSession).where(
                and_(PlanningSession.user_id == user_id, PlanningSession.is_active == True)
            )
        )
        ps = result.scalar_one_or_none()
        if not ps:
            ps = PlanningSession(user_id=user_id)
            session.add(ps)
            await session.commit()
            await session.refresh(ps)
        return ps


async def update_planning_session(session_id: int, messages: list):
    async with async_session_factory() as session:
        result = await session.execute(select(PlanningSession).where(PlanningSession.id == session_id))
        ps = result.scalar_one()
        ps.messages = json.dumps(messages, ensure_ascii=False)
        ps.updated_at = datetime.utcnow()
        await session.commit()


async def close_planning_session(session_id: int):
    async with async_session_factory() as session:
        result = await session.execute(select(PlanningSession).where(PlanningSession.id == session_id))
        ps = result.scalar_one_or_none()
        if ps:
            ps.is_active = False
            await session.commit()


async def get_all_users() -> list[User]:
    async with async_session_factory() as session:
        result = await session.execute(select(User))
        return list(result.scalars().all())
