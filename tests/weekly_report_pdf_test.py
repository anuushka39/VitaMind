
import pytest

from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.database.models import User, Meal
from app.schemas.schemas import (
    WeeklyNutritionAIResponse,
    WeeklyFoodRecommendation,
)


def previous_completed_week() -> date:
    """Return the Monday of the previous completed week."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    current_monday = today - timedelta(days=today.weekday())
    return current_monday - timedelta(days=7)


async def seed_user(test_engine, preferences=None):
    """Create a test user in the real test database."""
    session_factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    async with session_factory() as db:
        user = User(
            name="PDF Integration Test",
            timezone="Asia/Kolkata",
            preferences=preferences,
        )

        db.add(user)
        await db.commit()
        await db.refresh(user)

        return user.id


async def seed_meals(
    test_engine,
    user_id: int,
    week_start: date,
    nutrition_per_day=None,
):
    """Insert one fully recorded meal on each of five days."""
    session_factory = async_sessionmaker(
        test_engine,
        expire_on_commit=False,
    )

    if nutrition_per_day is None:
        nutrition_per_day = {
            "calories": Decimal("2000"),
            "protein": Decimal("75"),
            "carbohydrates": Decimal("250"),
            "fats": Decimal("65"),
        }

    async with session_factory() as db:
        meals = []

        for day_offset in range(5):
            consumed_date = week_start + timedelta(days=day_offset)

            meal = Meal(
                user_id=user_id,
                meal_type="lunch",
                description="Integration test meal",
                items=[],
                calories=nutrition_per_day["calories"],
                protein=nutrition_per_day["protein"],
                carbohydrates=nutrition_per_day["carbohydrates"],
                fats=nutrition_per_day["fats"],
                consumed_at=datetime.combine(
                    consumed_date,
                    time(hour=12),
                ),
            )

            meals.append(meal)

        db.add_all(meals)
        await db.commit()


def assert_valid_pdf(response):
    """Check the actual HTTP response contains a PDF."""
    assert response.status_code == 200

    assert response.headers["content-type"].startswith(
        "application/pdf"
    )

    disposition = response.headers.get("content-disposition", "")
    assert "attachment" in disposition
    assert "vitamind_weekly_report_" in disposition
    assert ".pdf" in disposition

    assert response.content.startswith(b"%PDF-")
    assert b"%%EOF" in response.content
    assert len(response.content) > 1000


@pytest.mark.asyncio
async def test_weekly_report_pdf_success(
    client,
    test_engine,
):
    """
    End-to-end:
    Database -> weekly report -> assessment -> PDF -> HTTP response.
    """

    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences={
            "region": "North India",
            "country": "India",
            "diet_type": "vegetarian",
            "goal": "maintain_weight",
            "allergies": [],
            "dietary_restrictions": [],
            "nutrition_targets": {
                "calories": 2000,
                "protein": 75,
                "carbohydrates": 250,
                "fats": 65,
            },
        },
    )

    await seed_meals(
        test_engine,
        user_id,
        week_start,
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}/pdf",
        params={"week_start": week_start.isoformat()},
    )

    assert_valid_pdf(response)


@pytest.mark.asyncio
async def test_weekly_report_pdf_with_gemini_recommendations(
    client,
    test_engine,
    monkeypatch,
):
    """
    Test the recommendation path using real database aggregation
    and a mocked Gemini response.
    """

    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences={
            "region": "North India",
            "country": "India",
            "diet_type": "vegetarian",
            "allergies": ["peanuts"],
            "dietary_restrictions": [],
            "nutrition_targets": {
                "calories": 2000,
                "protein": 75,
                "carbohydrates": 250,
                "fats": 65,
            },
        },
    )

    await seed_meals(
        test_engine,
        user_id,
        week_start,
        nutrition_per_day={
            "calories": Decimal("2000"),
            "protein": Decimal("30"),
            "carbohydrates": Decimal("250"),
            "fats": Decimal("65"),
        },
    )

    async def mock_gemini(report_data):
        assert report_data["region"] == "North India"
        assert report_data["diet_type"] == "vegetarian"
        assert "peanuts" in report_data["allergies"]
        assert any(
            gap["nutrient"] == "protein"
            for gap in report_data["identified_gaps"]
        )

        return WeeklyNutritionAIResponse(
            assessment="needs_improvement",
            summary="Protein intake is below target.",
            strengths=[],
            recommendations=[
                WeeklyFoodRecommendation(
                    nutrient_gap="protein",
                    foods=["Paneer", "Dal", "Greek yogurt"],
                    reason="These foods provide dietary protein.",
                )
            ],
        )

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        mock_gemini,
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}/pdf",
        params={"week_start": week_start.isoformat()},
    )

    assert_valid_pdf(response)


@pytest.mark.asyncio
async def test_weekly_report_pdf_insufficient_data(
    client,
    test_engine,
):
    """A PDF should still be generated when no meals are recorded."""

    week_start = previous_completed_week()

    user_id = await seed_user(
        test_engine,
        preferences={
            "nutrition_targets": {
                "calories": 2000,
                "protein": 75,
                "carbohydrates": 250,
                "fats": 65,
            }
        },
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}/pdf",
        params={"week_start": week_start.isoformat()},
    )

    assert_valid_pdf(response)


@pytest.mark.asyncio
async def test_weekly_report_pdf_user_not_found(
    client,
):
    """An unknown user should return 404, not a PDF."""

    response = await client.get(
        "/meals/weekly-report/999999999/pdf",
        params={
            "week_start": previous_completed_week().isoformat()
        },
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_weekly_report_pdf_rejects_non_monday(
    client,
    test_engine,
):
    """The report must reject a week_start that isn't Monday."""

    user_id = await seed_user(
        test_engine,
        preferences={
            "nutrition_targets": {
                "calories": 2000,
            }
        },
    )

    invalid_week_start = (
        previous_completed_week() + timedelta(days=1)
    )

    response = await client.get(
        f"/meals/weekly-report/{user_id}/pdf",
        params={
            "week_start": invalid_week_start.isoformat()
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "week_start must be a Monday."
    )


@pytest.mark.asyncio
async def test_weekly_report_pdf_rejects_incomplete_week(
    client,
    test_engine,
):
    """A current or future incomplete week must be rejected."""

    user_id = await seed_user(
        test_engine,
        preferences={
            "nutrition_targets": {
                "calories": 2000,
            }
        },
    )

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    current_monday = today - timedelta(days=today.weekday())

    response = await client.get(
        f"/meals/weekly-report/{user_id}/pdf",
        params={
            "week_start": current_monday.isoformat()
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == (
        "Only completed weeks can be requested."
    )
