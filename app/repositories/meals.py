from datetime import datetime
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import Meal


class MealRepository:
    @staticmethod
    async def create(db: AsyncSession, meal: Meal) -> Meal:
        db.add(meal)
        await db.commit()
        await db.refresh(meal)
        return meal

    @staticmethod
    async def get_by_id(db: AsyncSession, meal_id: int) -> Meal | None:
        return await db.get(Meal, meal_id)

    @staticmethod
    async def get_by_user(db: AsyncSession, user_id: int, limit: int, offset: int,) -> list[Meal]:
        result = await db.execute(
            select(Meal).where(Meal.user_id == user_id)
            .order_by(Meal.consumed_at.desc(), Meal.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_daily_summary(db: AsyncSession, user_id: int, start: datetime, end: datetime,):
        result = await db.execute(
            select(
                func.count(Meal.id),
                func.coalesce(func.sum(Meal.calories), 0),
                func.coalesce(func.sum(Meal.protein), 0),
                func.coalesce(func.sum(Meal.carbohydrates), 0),
                func.coalesce(func.sum(Meal.fats), 0),
            ).where(
                Meal.user_id == user_id,
                Meal.consumed_at >= start,
                Meal.consumed_at < end,
            )
        )
        return result.one()

    @staticmethod
    async def get_weekly_summary(db: AsyncSession, user_id: int, start: datetime, end: datetime,):
        result = await db.execute(
            select(
                func.count(Meal.id).label("meal_count"),
                func.coalesce(func.sum(Meal.calories), 0).label("calories"),
                func.coalesce(func.sum(Meal.protein), 0).label("protein"),
                func.coalesce(func.sum(Meal.carbohydrates), 0).label("carbohydrates"),
                func.coalesce(func.sum(Meal.fats), 0).label("fats"),
                func.count(Meal.calories).label("calories_logged"),
                func.count(Meal.protein).label("protein_logged"),
                func.count(Meal.carbohydrates).label("carbohydrates_logged"),
                func.count(Meal.fats).label("fats_logged"),

                func.count(func.distinct(func.date(Meal.consumed_at))).label("days_logged"),
            ).where(
                Meal.user_id == user_id,
                Meal.consumed_at >= start,
                Meal.consumed_at < end,
            )
        )
        return result.one()
