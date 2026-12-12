
from datetime import datetime, timedelta
import logging

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.connection import SessionFactory
from app.database.models import Reminder
from app.repositories.reminders import ReminderRepository
from app.schemas.schemas import ReminderCreate, ReminderUpdate
from app.integrations.telegram import send_telegram_message

logger = logging.getLogger(__name__)


DEFAULT_REMINDERS = [
    {
        "reminder_type": "breakfast",
        "time": "08:00",
        "message": "Good morning! 🌞 Time for breakfast. Start your day with a nutritious meal.",
    },
    {
        "reminder_type": "lunch",
        "time": "13:00",
        "message": "Lunch time! 🍱 Take a break and enjoy a balanced meal.",
    },
    {
        "reminder_type": "dinner",
        "time": "20:00",
        "message": "Dinner time! 🍽️ Try to have a light and balanced meal.",
    },
    {
        "reminder_type": "water",
        "time": "10:00",
        "message": "💧 Time to drink some water. Stay hydrated!",
    },
    {
        "reminder_type": "water",
        "time": "12:00",
        "message": "💧 Don't forget to drink water!",
    },
    {
        "reminder_type": "water",
        "time": "15:00",
        "message": "💧 Take a hydration break!",
    },
    {
        "reminder_type": "water",
        "time": "17:00",
        "message": "💧 Have some water and keep yourself hydrated.",
    },
    {
        "reminder_type": "exercise",
        "time": "18:00",
        "message": "🏃 Time to move! Take a walk or do some light exercise.",
    },
    {
        "reminder_type": "sleep",
        "time": "22:00",
        "message": "🌙 Time to wind down. Get ready for a good night's sleep.",
    },
]


class ReminderService:

    @staticmethod
    async def create_reminder(
        db: AsyncSession,
        data: ReminderCreate,
    ) -> Reminder:

        if not await ReminderRepository.user_exists(db, data.user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        reminder = Reminder(**data.model_dump())

        return await ReminderRepository.create(db, reminder)

    @staticmethod
    async def create_default_reminders(
        db: AsyncSession,
        user_id: int,
    ) -> list[Reminder]:

        if not await ReminderRepository.user_exists(db, user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        created = []

        now = datetime.now()

        for item in DEFAULT_REMINDERS:

            hour, minute = map(int, item["time"].split(":"))

            scheduled_at = now.replace(
                hour=hour,
                minute=minute,
                second=0,
                microsecond=0,
            )

            if scheduled_at <= now:
                scheduled_at += timedelta(days=1)

            reminder = Reminder(
                user_id=user_id,
                reminder_type=item["reminder_type"],
                message=item["message"],
                scheduled_at=scheduled_at,
                frequency="daily",
                is_active=True,
            )

            created.append(reminder)

        db.add_all(created)
        await db.commit()

        for reminder in created:
            await db.refresh(reminder)

        return created

    @staticmethod
    async def get_reminder(
        db: AsyncSession,
        reminder_id: int,
        user_id: int,
    ) -> Reminder:

        reminder = await ReminderRepository.get_by_id(
            db, reminder_id, user_id
        )

        if reminder is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Reminder not found.",
            )

        return reminder

    @staticmethod
    async def get_user_reminders(
        db: AsyncSession,
        user_id: int,
        limit: int,
        offset: int,
        reminder_type: str | None = None,
        is_active: bool | None = None,
    ) -> list[Reminder]:

        if not await ReminderRepository.user_exists(db, user_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        return await ReminderRepository.get_by_user(
            db=db,
            user_id=user_id,
            limit=limit,
            offset=offset,
            reminder_type=reminder_type,
            is_active=is_active,
        )

    @staticmethod
    async def update_reminder(
        db: AsyncSession,
        reminder_id: int,
        user_id: int,
        data: ReminderUpdate,
    ) -> Reminder:

        reminder = await ReminderService.get_reminder(
            db, reminder_id, user_id
        )

        updates = data.model_dump(exclude_unset=True)

        if not updates:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="At least one field must be provided.",
            )

        if "scheduled_at" in updates:
            if updates["scheduled_at"] is None:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="scheduled_at cannot be null.",
                )

            reminder.last_sent_at = None

        return await ReminderRepository.update(db, reminder, updates)

    @staticmethod
    async def check_due_reminders():

        sent_reminders = []

        async with SessionFactory() as db:

            now = datetime.now()

            reminders = await ReminderRepository.get_due_reminders(
                db, now
            )

            for reminder in reminders:

                try:
                    user = reminder.user

                    if not user or not user.telegram_id:
                        logger.warning(
                            "Reminder %s skipped: no Telegram ID",
                            reminder.id,
                        )
                        continue

                    message = (
                        reminder.message
                        or f"Time for your {reminder.reminder_type} reminder!"
                    )

                    await send_telegram_message(
                        str(user.telegram_id),
                        message,
                    )

                    await ReminderRepository.mark_as_sent(
                        db,
                        reminder,
                        datetime.now(),
                    )

                    sent_reminders.append(reminder)

                    logger.info(
                        "Reminder %s delivered to user %s",
                        reminder.id,
                        reminder.user_id,
                    )

                except Exception:
                    await db.rollback()

                    logger.exception(
                        "Failed to deliver reminder %s",
                        reminder.id,
                    )

        return sent_reminders
