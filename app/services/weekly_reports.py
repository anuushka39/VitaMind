import logging
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import User
from app.repositories.meals import MealRepository
from app.integrations.gemini import generate_weekly_nutrition_insights
from app.schemas.schemas import WeeklyNutritionReport, WeeklyNutritionTargets


logger = logging.getLogger(__name__)

NUTRIENT_FIELDS = ( "calories", "protein", "carbohydrates", "fats",)


MINIMUM_LOGGED_DAYS = 5
MINIMUM_DATA_COVERAGE = 80.0
TARGET_TOLERANCE = 0.10


class WeeklyReportService:

    @staticmethod
    def _get_previous_week(today: date) -> date:
        current_monday = today - timedelta(days=today.weekday())
        return current_monday - timedelta(days=7)

    @staticmethod
    def _get_targets(
        preferences: dict | None,
    ) -> WeeklyNutritionTargets | None:

        if not isinstance(preferences, dict):
            return None

        raw_targets = preferences.get("nutrition_targets")

        if not isinstance(raw_targets, dict):
            return None

        try:
            targets = WeeklyNutritionTargets.model_validate(raw_targets)
        except Exception:
            logger.warning("Invalid nutrition targets in user preferences.")
            return None

        if not any(
            getattr(targets, field) is not None
            for field in NUTRIENT_FIELDS
        ):
            return None

        return targets

    @staticmethod
    def _to_float(value) -> float:
        return round(float(value or 0), 2)

    @staticmethod
    def _calculate_coverage(
        row,
        meal_count: int,
    ) -> dict[str, float]:

        if meal_count == 0:
            return {field: 0.0 for field in NUTRIENT_FIELDS}

        return {
            field: round(
                (getattr(row, f"{field}_logged") or 0)
                / meal_count * 100,
                2,
            )
            for field in NUTRIENT_FIELDS
        }

    @staticmethod
    def _has_sufficient_data(
        days_logged: int,
        targets: WeeklyNutritionTargets | None,
        coverage: dict[str, float],
    ) -> bool:

        if days_logged < MINIMUM_LOGGED_DAYS or targets is None:
            return False

        configured_fields = [
            field
            for field in NUTRIENT_FIELDS
            if getattr(targets, field) is not None
        ]

        return bool(configured_fields) and all(
            coverage[field] >= MINIMUM_DATA_COVERAGE
            for field in configured_fields
        )

    @staticmethod
    def _identify_gaps(
        averages: dict[str, float],
        targets: WeeklyNutritionTargets,
    ) -> list[dict]:

        gaps = []

        for field in NUTRIENT_FIELDS:
            target = getattr(targets, field)

            if target is None:
                continue

            actual = averages[field]
            target_value = float(target)

            if actual < target_value * (1 - TARGET_TOLERANCE):
                gaps.append({
                    "nutrient": field,
                    "direction": "below_target",
                    "average": actual,
                    "target": target_value,
                })

            elif actual > target_value * (1 + TARGET_TOLERANCE):
                gaps.append({
                    "nutrient": field,
                    "direction": "above_target",
                    "average": actual,
                    "target": target_value,
                })

        return gaps

    @staticmethod
    async def get_weekly_report(
        db: AsyncSession,
        user_id: int,
        week_start: date | None = None,
    ) -> WeeklyNutritionReport:

        user = await db.get(User, user_id)

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found.",
            )

        try:
            timezone = ZoneInfo(user.timezone or "Asia/Kolkata")
        except (ZoneInfoNotFoundError, ValueError):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid timezone configured for this user.",
            )

        now = datetime.now(timezone)

        start_date = (
            week_start
            if week_start is not None
            else WeeklyReportService._get_previous_week(now.date())
        )

        if start_date.weekday() != 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="week_start must be a Monday.",
            )

        end_date = start_date + timedelta(days=7)

        # Only completed Monday-Sunday weeks are accepted.
        if end_date > now.date():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only completed weeks can be requested.",
            )

        # Assumes consumed_at is stored as local naive datetime.
        start_datetime = datetime.combine(start_date, time.min)
        end_datetime = datetime.combine(end_date, time.min)

        row = await MealRepository.get_weekly_summary(
            db=db,
            user_id=user_id,
            start=start_datetime,
            end=end_datetime,
        )

        meal_count = int(row.meal_count or 0)
        days_logged = int(row.days_logged or 0)

        totals = {
            field: WeeklyReportService._to_float(
                getattr(row, field)
            )
            for field in NUTRIENT_FIELDS
        }

        averages = {
            field: (
                round(value / days_logged, 2)
                if days_logged
                else 0.0
            )
            for field, value in totals.items()
        }

        coverage = WeeklyReportService._calculate_coverage(
            row,
            meal_count,
        )

        targets = WeeklyReportService._get_targets(
            user.preferences
        )

        report_data = {
            "region": (user.preferences or {}).get("region"),
            "country": (user.preferences or {}).get("country"),
            "diet_type": (user.preferences or {}).get("diet_type"),
            "goal": (user.preferences or {}).get("goal"),
            "allergies": (user.preferences or {}).get("allergies", []),
            "dietary_restrictions": (
                user.preferences or {}
            ).get("dietary_restrictions", []),
            "targets": (
                targets.model_dump(exclude_none=True)
                if targets else None
            ),
            "meal_count": meal_count,
            "days_logged": days_logged,
            "totals": totals,
            "averages_per_logged_day": averages,
            "data_coverage": coverage,
        }

        strengths = []
        recommendations = []

        # Case 1: No meals logged.
        if meal_count == 0:
            assessment = "insufficient_data"
            summary = (
                "No meals were logged during this week. "
                "Log meals regularly to receive nutrition insights."
            )

        # Case 2: Insufficient nutrition information.
        elif not WeeklyReportService._has_sufficient_data(
            days_logged,
            targets,
            coverage,
        ):
            assessment = "insufficient_data"
            summary = (
                "There isn't enough complete meal data or configured "
                "nutrition targets to assess your weekly intake reliably."
            )

        else:
            gaps = WeeklyReportService._identify_gaps(
                averages,
                targets,
            )

            report_data["identified_gaps"] = gaps

            if not gaps:
                assessment = "good"
                summary = (
                    "Your recorded weekly nutrition intake is within "
                    "10% of your configured targets. Good work!"
                )
                strengths = [
                    "Your recorded nutritional intake is aligned "
                    "with your configured targets."
                ]

            else:
                assessment = "needs_improvement"
                summary = (
                    "Some parts of your weekly nutrition intake differ "
                    "from your configured targets. Here are some "
                    "food suggestions to help improve your intake."
                )

                try:
                    ai_result = await generate_weekly_nutrition_insights(
                        report_data
                    )

                    recommendations = ai_result.recommendations

                except Exception:
                    logger.exception(
                        "Weekly nutrition recommendations failed for user %s",
                        user_id,
                    )

        return WeeklyNutritionReport(
            user_id=user_id,
            week_start=start_date,
            week_end=end_date - timedelta(days=1),
            meal_count=meal_count,
            days_logged=days_logged,
            total_calories=totals["calories"],
            total_protein=totals["protein"],
            total_carbohydrates=totals["carbohydrates"],
            total_fats=totals["fats"],
            average_calories=averages["calories"],
            average_protein=averages["protein"],
            average_carbohydrates=averages["carbohydrates"],
            average_fats=averages["fats"],
            data_coverage=coverage,
            targets=targets,
            assessment=assessment,
            summary=summary,
            strengths=strengths,
            recommendations=recommendations,
        )
