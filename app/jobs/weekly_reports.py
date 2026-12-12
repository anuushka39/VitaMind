
import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.database.connection import SessionFactory
from app.database.models import User
from app.services.weekly_reports import WeeklyReportService
from app.services.weekly_report_pdf import generate_weekly_report_pdf
from app.integrations.telegram import send_telegram_document

logger = logging.getLogger(__name__)


async def send_weekly_reports():
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    week_start = today - timedelta(days=today.weekday())
    week_end = today - timedelta(days=1)

    async with SessionFactory() as db:
        result = await db.execute(
            select(User).where(User.telegram_id.is_not(None))
        )
        users = result.scalars().all()

        for user in users:
            try:
                report = await WeeklyReportService.get_weekly_report(
                    db, user.id, week_start, week_end
                )

                pdf = await asyncio.to_thread(
                    generate_weekly_report_pdf, report
                )

                filename = f"vitamind_weekly_report_{week_start}_{week_end}.pdf"

                await send_telegram_document(
                    user.telegram_id, pdf, filename
                )

                logger.info("Weekly report sent to user %s", user.id)

            except Exception:
                logger.exception("Weekly report failed for user %s", user.id)
