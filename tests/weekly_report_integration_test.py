
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.database.models import User, Meal
from app.repositories.meals import MealRepository
from app.schemas.schemas import (
    WeeklyFoodRecommendation,
    WeeklyNutritionAIResponse,
)


# --------------------------------------------------
# HELPERS
# --------------------------------------------------

def previous_completed_week() -> date:
    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    current_monday = today - timedelta(days=today.weekday())

    return current_monday - timedelta(days=7)


def nutrition_preferences():
    return {
        "region": "North India",
        "country": "India",
        "diet_type": "vegetarian",
        "goal": "maintain_weight",
        "allergies": ["peanuts"],
        "dietary_restrictions": [],
        "nutrition_targets": {
            "calories": 2000,
            "protein": 75,
            "carbohydrates": 250,
            "fats": 65,
        },
    }


async def seed_user(
    test_engine,
    preferences=None,
    timezone="Asia/Kolkata",
):
    session_factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    async with session_factory() as db:
        user = User(
            name="Weekly Report Test User",
            telegram_id="weekly-report-test-user",
            timezone=timezone,
            preferences=preferences or {},
        )

        db.add(user)
        await db.commit()
        await db.refresh(user)

        return user.id


async def seed_meals(
    test_engine,
    user_id: int,
    week_start: date,
    days: int = 6,
    meals_per_day: int = 3,
    calories: str = "667",
    protein: str = "25",
    carbohydrates: str = "83.33",
    fats: str = "21.67",
):
    session_factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    async with session_factory() as db:
        meals = []

        for day_offset in range(days):
            consumed_date = week_start + timedelta(
                days=day_offset
            )

            for meal_number in range(meals_per_day):
                meals.append(
                    Meal(
                        user_id=user_id,
                        meal_type="lunch",
                        description="Test meal",
                        items=[
                            {
                                "name": "Dal and rice",
                                "unit": "1 serving",
                            }
                        ],
                        calories=Decimal(calories),
                        protein=Decimal(protein),
                        carbohydrates=Decimal(carbohydrates),
                        fats=Decimal(fats),
                        consumed_at=datetime.combine(
                            consumed_date,
                            time(hour=12 + meal_number),
                        ),
                    )
                )

        db.add_all(meals)
        await db.commit()


def create_ai_response():
    return WeeklyNutritionAIResponse(
        assessment="needs_improvement",
        summary="Your protein intake is below your configured target.",
        strengths=[],
        recommendations=[
            WeeklyFoodRecommendation(
                nutrient_gap="protein",
                foods=["Dal", "Paneer", "Chana"],
                reason="These vegetarian foods can help increase protein intake.",
            )
        ],
    )


# --------------------------------------------------
# API INTEGRATION TESTS
# --------------------------------------------------

@pytest.mark.anyio
async def test_weekly_report_api_success(
    client: AsyncClient,
    test_engine,
):
    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences=nutrition_preferences(),
    )

    await seed_meals(
        test_engine,
        user_id,
        week_start,
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}",
        params={"week_start": week_start.isoformat()},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["user_id"] == user_id
    assert data["week_start"] == week_start.isoformat()
    assert data["week_end"] == (
        week_start + timedelta(days=6)
    ).isoformat()

    assert data["meal_count"] == 18
    assert data["days_logged"] == 6

    assert data["assessment"] == "good"

    assert data["average_calories"] == pytest.approx(2001)
    assert data["average_protein"] == pytest.approx(75)
    assert data["average_carbohydrates"] == pytest.approx(249.99)
    assert data["average_fats"] == pytest.approx(65.01)

    assert data["data_coverage"]["calories"] == 100
    assert data["data_coverage"]["protein"] == 100

    assert data["targets"]["calories"] == 2000
    assert data["targets"]["protein"] == 75

    assert data["strengths"]
    assert data["recommendations"] == []


@pytest.mark.anyio
async def test_weekly_report_api_no_meals(
    client: AsyncClient,
    test_engine,
):
    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences=nutrition_preferences(),
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}",
        params={"week_start": week_start.isoformat()},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["assessment"] == "insufficient_data"
    assert data["meal_count"] == 0
    assert data["days_logged"] == 0

    assert data["total_calories"] == 0
    assert data["total_protein"] == 0

    assert data["recommendations"] == []
    assert data["strengths"] == []


@pytest.mark.anyio
async def test_weekly_report_api_user_not_found(
    client: AsyncClient,
):
    response = await client.get(
        "/meals/weekly-report/999999",
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "User not found."


@pytest.mark.anyio
async def test_weekly_report_api_rejects_non_monday(
    client: AsyncClient,
    test_engine,
):
    user_id = await seed_user(
        test_engine,
        preferences=nutrition_preferences(),
    )

    invalid_week = previous_completed_week() + timedelta(days=1)

    response = await client.get(
        f"/meals/weekly-report/{user_id}",
        params={"week_start": invalid_week.isoformat()},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "week_start must be a Monday."


@pytest.mark.anyio
async def test_weekly_report_api_rejects_incomplete_week(
    client: AsyncClient,
    test_engine,
):
    user_id = await seed_user(
        test_engine,
        preferences=nutrition_preferences(),
    )

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    current_monday = today - timedelta(days=today.weekday())
    incomplete_week = current_monday

    response = await client.get(
        f"/meals/weekly-report/{user_id}",
        params={"week_start": incomplete_week.isoformat()},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Only completed weeks can be requested."


@pytest.mark.anyio
async def test_weekly_report_api_nutrition_gap_and_recommendations(
    client: AsyncClient,
    test_engine,
    monkeypatch,
):
    from unittest.mock import AsyncMock

    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences=nutrition_preferences(),
    )

    await seed_meals(
        test_engine,
        user_id,
        week_start,
        protein="10",
    )

    gemini_mock = AsyncMock(
        return_value=create_ai_response()
    )

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}",
        params={"week_start": week_start.isoformat()},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["assessment"] == "needs_improvement"
    assert data["average_protein"] == pytest.approx(30)

    assert len(data["recommendations"]) == 1

    recommendation = data["recommendations"][0]

    assert recommendation["nutrient_gap"] == "protein"
    assert "Paneer" in recommendation["foods"]

    gemini_mock.assert_awaited_once()

    report_data = gemini_mock.await_args.args[0]

    assert report_data["region"] == "North India"
    assert report_data["diet_type"] == "vegetarian"
    assert report_data["allergies"] == ["peanuts"]

    assert report_data["identified_gaps"][0]["nutrient"] == "protein"


@pytest.mark.anyio
async def test_weekly_report_api_user_without_targets(
    client: AsyncClient,
    test_engine,
):
    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences={
            "region": "North India",
            "diet_type": "vegetarian",
        },
    )

    await seed_meals(
        test_engine,
        user_id,
        week_start,
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}",
        params={"week_start": week_start.isoformat()},
    )

    assert response.status_code == 200

    data = response.json()

    assert data["assessment"] == "insufficient_data"
    assert data["targets"] is None
    assert data["recommendations"] == []


# --------------------------------------------------
# REPOSITORY INTEGRATION TESTS
# Actual SQLAlchemy queries against test database
# --------------------------------------------------

@pytest.mark.anyio
async def test_weekly_summary_repository_aggregation(
    test_engine,
):
    week_start = previous_completed_week()

    session_factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    async with session_factory() as db:
        user = User(
            name="Repository Test User",
            telegram_id="weekly-repository-user",
            timezone="Asia/Kolkata",
            preferences={},
        )

        db.add(user)
        await db.flush()

        user_id = user.id

        meals = [
            Meal(
                user_id=user_id,
                meal_type="breakfast",
                description="Meal one",
                calories=Decimal("500"),
                protein=Decimal("20"),
                carbohydrates=Decimal("60"),
                fats=Decimal("15"),
                consumed_at=datetime.combine(
                    week_start,
                    time(9),
                ),
            ),
            Meal(
                user_id=user_id,
                meal_type="lunch",
                description="Meal two",
                calories=Decimal("700"),
                protein=Decimal("30"),
                carbohydrates=Decimal("90"),
                fats=Decimal("20"),
                consumed_at=datetime.combine(
                    week_start + timedelta(days=1),
                    time(13),
                ),
            ),
            Meal(
                user_id=user_id,
                meal_type="dinner",
                description="Meal three",
                calories=Decimal("600"),
                protein=None,
                carbohydrates=Decimal("70"),
                fats=Decimal("18"),
                consumed_at=datetime.combine(
                    week_start + timedelta(days=1),
                    time(20),
                ),
            ),
            # Exactly at end boundary: must be excluded.
            Meal(
                user_id=user_id,
                meal_type="breakfast",
                description="Outside week",
                calories=Decimal("900"),
                protein=Decimal("40"),
                carbohydrates=Decimal("100"),
                fats=Decimal("30"),
                consumed_at=datetime.combine(
                    week_start + timedelta(days=7),
                    time(8),
                ),
            ),
        ]

        db.add_all(meals)
        await db.commit()

        start = datetime.combine(week_start, time.min)
        end = datetime.combine(
            week_start + timedelta(days=7),
            time.min,
        )

        row = await MealRepository.get_weekly_summary(
            db=db,
            user_id=user_id,
            start=start,
            end=end,
        )

        assert row.meal_count == 3
        assert row.days_logged == 2

        assert float(row.calories) == pytest.approx(1800)
        assert float(row.protein) == pytest.approx(50)
        assert float(row.carbohydrates) == pytest.approx(220)
        assert float(row.fats) == pytest.approx(53)

        assert row.calories_logged == 3
        assert row.protein_logged == 2
        assert row.carbohydrates_logged == 3
        assert row.fats_logged == 3


@pytest.mark.anyio
async def test_weekly_summary_repository_user_isolation(
    test_engine,
):
    week_start = previous_completed_week()

    session_factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    async with session_factory() as db:
        user_one = User(
            name="User One",
            telegram_id="weekly-isolation-one",
            timezone="Asia/Kolkata",
            preferences={},
        )

        user_two = User(
            name="User Two",
            telegram_id="weekly-isolation-two",
            timezone="Asia/Kolkata",
            preferences={},
        )

        db.add_all([user_one, user_two])
        await db.flush()

        db.add_all([
            Meal(
                user_id=user_one.id,
                meal_type="lunch",
                description="User one meal",
                calories=Decimal("500"),
                protein=Decimal("20"),
                carbohydrates=Decimal("60"),
                fats=Decimal("15"),
                consumed_at=datetime.combine(
                    week_start,
                    time(12),
                ),
            ),
            Meal(
                user_id=user_two.id,
                meal_type="lunch",
                description="User two meal",
                calories=Decimal("1500"),
                protein=Decimal("80"),
                carbohydrates=Decimal("180"),
                fats=Decimal("50"),
                consumed_at=datetime.combine(
                    week_start,
                    time(12),
                ),
            ),
        ])

        await db.commit()

        start = datetime.combine(week_start, time.min)
        end = datetime.combine(
            week_start + timedelta(days=7),
            time.min,
        )

        row_one = await MealRepository.get_weekly_summary(
            db,
            user_one.id,
            start,
            end,
        )

        row_two = await MealRepository.get_weekly_summary(
            db,
            user_two.id,
            start,
            end,
        )

        assert float(row_one.calories) == pytest.approx(500)
        assert float(row_two.calories) == pytest.approx(1500)

        assert row_one.meal_count == 1
        assert row_two.meal_count == 1
