
import logging
from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from app.services.weekly_reports import WeeklyReportService
from app.schemas.schemas import WeeklyFoodRecommendation


# --------------------------------------------------
# TEST HELPERS
# --------------------------------------------------

VALID_WEEK = date(2024, 1, 1)  # Monday, completed week


def create_user(
    preferences=None,
    timezone="Asia/Kolkata",
):
    return SimpleNamespace(
        id=1,
        name="Test User",
        timezone=timezone,
        preferences=preferences or {},
    )


def create_targets():
    return {
        "nutrition_targets": {
            "calories": 2000,
            "protein": 75,
            "carbohydrates": 250,
            "fats": 65,
        },
        "region": "North India",
        "country": "India",
        "diet_type": "vegetarian",
        "goal": "maintain_weight",
        "allergies": ["peanuts"],
        "dietary_restrictions": [],
    }


def create_summary_row(
    meal_count=18,
    days_logged=6,
    calories=12000,
    protein=450,
    carbohydrates=1500,
    fats=390,
    calories_logged=None,
    protein_logged=None,
    carbohydrates_logged=None,
    fats_logged=None,
):
    return SimpleNamespace(
        meal_count=meal_count,
        days_logged=days_logged,
        calories=Decimal(str(calories)),
        protein=Decimal(str(protein)),
        carbohydrates=Decimal(str(carbohydrates)),
        fats=Decimal(str(fats)),
        calories_logged=(
            calories_logged if calories_logged is not None
            else meal_count
        ),
        protein_logged=(
            protein_logged if protein_logged is not None
            else meal_count
        ),
        carbohydrates_logged=(
            carbohydrates_logged if carbohydrates_logged is not None
            else meal_count
        ),
        fats_logged=(
            fats_logged if fats_logged is not None
            else meal_count
        ),
    )


def create_ai_response():
    return SimpleNamespace(
        recommendations=[
            WeeklyFoodRecommendation(
                nutrient_gap="protein",
                foods=["Dal", "Paneer", "Chana"],
                reason="These foods can help increase protein intake.",
            )
        ],
        assessment="needs_improvement",
        summary="Your protein intake is below your configured target.",
        strengths=[],
    )


def setup_service(
    monkeypatch,
    user=None,
    row=None,
):
    db = AsyncMock()

    db.get = AsyncMock(
        return_value=user or create_user(create_targets())
    )

    row = row or create_summary_row()

    repository_mock = AsyncMock(return_value=row)

    monkeypatch.setattr(
        "app.services.weekly_reports.MealRepository.get_weekly_summary",
        repository_mock,
    )

    return db, repository_mock


# --------------------------------------------------
# USER VALIDATION
# --------------------------------------------------

@pytest.mark.anyio
async def test_weekly_report_user_not_found(monkeypatch):

    db = AsyncMock()
    db.get = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as exc:
        await WeeklyReportService.get_weekly_report(
            db=db,
            user_id=999,
            week_start=VALID_WEEK,
        )

    assert exc.value.status_code == 404
    assert exc.value.detail == "User not found."


@pytest.mark.anyio
async def test_weekly_report_invalid_timezone(monkeypatch):

    user = create_user(
        preferences=create_targets(),
        timezone="Invalid/Timezone",
    )

    db = AsyncMock()
    db.get = AsyncMock(return_value=user)

    with pytest.raises(HTTPException) as exc:
        await WeeklyReportService.get_weekly_report(
            db=db,
            user_id=1,
            week_start=VALID_WEEK,
        )

    assert exc.value.status_code == 400
    assert "Invalid timezone" in exc.value.detail


# --------------------------------------------------
# WEEK VALIDATION
# --------------------------------------------------

@pytest.mark.anyio
async def test_week_start_must_be_monday(monkeypatch):

    db, repository_mock = setup_service(monkeypatch)

    with pytest.raises(HTTPException) as exc:
        await WeeklyReportService.get_weekly_report(
            db=db,
            user_id=1,
            week_start=date(2024, 1, 2),  # Tuesday
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "week_start must be a Monday."

    repository_mock.assert_not_called()


@pytest.mark.anyio
async def test_future_or_incomplete_week_rejected(monkeypatch):

    db, repository_mock = setup_service(monkeypatch)

    today = datetime.now().date()
    current_monday = today - timedelta(days=today.weekday())
    future_monday = current_monday + timedelta(days=7)

    with pytest.raises(HTTPException) as exc:
        await WeeklyReportService.get_weekly_report(
            db=db,
            user_id=1,
            week_start=future_monday,
        )

    assert exc.value.status_code == 400
    assert exc.value.detail == "Only completed weeks can be requested."

    repository_mock.assert_not_called()


# --------------------------------------------------
# NO MEALS
# --------------------------------------------------

@pytest.mark.anyio
async def test_weekly_report_no_meals(monkeypatch):

    db, repository_mock = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=0,
            days_logged=0,
            calories=0,
            protein=0,
            carbohydrates=0,
            fats=0,
        ),
    )

    gemini_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.assessment == "insufficient_data"
    assert report.meal_count == 0
    assert report.days_logged == 0

    assert report.total_calories == 0
    assert report.total_protein == 0

    assert report.strengths == []
    assert report.recommendations == []

    gemini_mock.assert_not_called()
    repository_mock.assert_awaited_once()


# --------------------------------------------------
# INSUFFICIENT DATA
# --------------------------------------------------

@pytest.mark.anyio
async def test_insufficient_logged_days(monkeypatch):

    db, _ = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=10,
            days_logged=4,
        ),
    )

    gemini_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.assessment == "insufficient_data"
    assert report.days_logged == 4

    gemini_mock.assert_not_called()


@pytest.mark.anyio
async def test_insufficient_nutrition_data_coverage(monkeypatch):

    db, _ = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=18,
            days_logged=6,
            protein_logged=10,
        ),
    )

    gemini_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.assessment == "insufficient_data"
    assert report.data_coverage["protein"] == round(10 / 18 * 100, 2)

    gemini_mock.assert_not_called()


@pytest.mark.anyio
async def test_missing_nutrition_targets(monkeypatch):

    db, _ = setup_service(
        monkeypatch,
        user=create_user(preferences={}),
    )

    gemini_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.assessment == "insufficient_data"
    assert report.targets is None

    gemini_mock.assert_not_called()


# --------------------------------------------------
# GOOD NUTRITION
# --------------------------------------------------

@pytest.mark.anyio
async def test_weekly_report_good_nutrition(monkeypatch):

    db, _ = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=18,
            days_logged=6,
            calories=12000,
            protein=450,
            carbohydrates=1500,
            fats=390,
        ),
    )

    gemini_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.assessment == "good"

    assert report.average_calories == 2000
    assert report.average_protein == 75
    assert report.average_carbohydrates == 250
    assert report.average_fats == 65

    assert report.recommendations == []
    assert report.strengths

    assert "Good work" in report.summary

    # Gemini should not be called when nutrition is aligned.
    gemini_mock.assert_not_called()


# --------------------------------------------------
# NUTRITION GAPS
# --------------------------------------------------

@pytest.mark.anyio
async def test_weekly_report_nutrition_gaps(monkeypatch):

    db, _ = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=18,
            days_logged=6,
            calories=12000,
            protein=360,  # 60g average, target is 75g
            carbohydrates=1500,
            fats=390,
        ),
    )

    ai_response = create_ai_response()

    gemini_mock = AsyncMock(return_value=ai_response)

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.assessment == "needs_improvement"

    assert report.average_protein == 60

    assert len(report.recommendations) == 1
    assert report.recommendations[0].nutrient_gap == "protein"

    gemini_mock.assert_awaited_once()

    passed_data = gemini_mock.await_args.args[0]

    assert passed_data["region"] == "North India"
    assert passed_data["diet_type"] == "vegetarian"
    assert passed_data["allergies"] == ["peanuts"]

    assert passed_data["identified_gaps"][0]["nutrient"] == "protein"


@pytest.mark.anyio
async def test_weekly_report_gemini_failure(monkeypatch, caplog):

    db, _ = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=18,
            days_logged=6,
            protein=360,
        ),
    )

    gemini_mock = AsyncMock(
        side_effect=RuntimeError("Gemini API unavailable")
    )

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    with caplog.at_level(logging.ERROR):
        report = await WeeklyReportService.get_weekly_report(
            db=db,
            user_id=1,
            week_start=VALID_WEEK,
        )

    # The report should still be available.
    assert report.assessment == "needs_improvement"
    assert report.recommendations == []

    assert "Weekly nutrition recommendations failed" in caplog.text


# --------------------------------------------------
# TARGET VALIDATION AND GAP CALCULATION
# --------------------------------------------------

def test_get_targets_valid():

    targets = WeeklyReportService._get_targets(
        create_targets()
    )

    assert targets is not None
    assert targets.calories == 2000
    assert targets.protein == 75


def test_get_targets_invalid():

    targets = WeeklyReportService._get_targets({
        "nutrition_targets": {
            "calories": -100,
            "protein": "invalid",
        }
    })

    assert targets is None


def test_get_targets_empty():

    targets = WeeklyReportService._get_targets({
        "nutrition_targets": {}
    })

    assert targets is None


def test_identify_gaps_below_target():

    targets = WeeklyReportService._get_targets(
        create_targets()
    )

    averages = {
        "calories": 2000,
        "protein": 60,
        "carbohydrates": 250,
        "fats": 65,
    }

    gaps = WeeklyReportService._identify_gaps(
        averages,
        targets,
    )

    assert len(gaps) == 1
    assert gaps[0]["nutrient"] == "protein"
    assert gaps[0]["direction"] == "below_target"


def test_identify_gaps_above_target():

    targets = WeeklyReportService._get_targets(
        create_targets()
    )

    averages = {
        "calories": 2500,
        "protein": 75,
        "carbohydrates": 250,
        "fats": 65,
    }

    gaps = WeeklyReportService._identify_gaps(
        averages,
        targets,
    )

    assert len(gaps) == 1
    assert gaps[0]["nutrient"] == "calories"
    assert gaps[0]["direction"] == "above_target"


def test_identify_gaps_within_tolerance():

    targets = WeeklyReportService._get_targets(
        create_targets()
    )

    averages = {
        "calories": 2100,
        "protein": 75,
        "carbohydrates": 260,
        "fats": 68,
    }

    gaps = WeeklyReportService._identify_gaps(
        averages,
        targets,
    )

    assert gaps == []


# --------------------------------------------------
# WEEKLY DATE AND AVERAGE CALCULATIONS
# --------------------------------------------------

def test_get_previous_week():

    result = WeeklyReportService._get_previous_week(
        date(2026, 12, 12)
    )

    assert result == date(2026, 11, 30)
    assert result.weekday() == 0


@pytest.mark.anyio
async def test_weekly_report_averages_use_logged_days(monkeypatch):

    db, _ = setup_service(
        monkeypatch,
        row=create_summary_row(
            meal_count=15,
            days_logged=5,
            calories=10000,
            protein=375,
            carbohydrates=1250,
            fats=325,
        ),
    )

    gemini_mock = AsyncMock()

    monkeypatch.setattr(
        "app.services.weekly_reports.generate_weekly_nutrition_insights",
        gemini_mock,
    )

    report = await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    assert report.days_logged == 5
    assert report.average_calories == 2000
    assert report.average_protein == 75
    assert report.average_carbohydrates == 250
    assert report.average_fats == 65


@pytest.mark.anyio
async def test_weekly_report_queries_correct_date_range(monkeypatch):

    db, repository_mock = setup_service(monkeypatch)

    await WeeklyReportService.get_weekly_report(
        db=db,
        user_id=1,
        week_start=VALID_WEEK,
    )

    kwargs = repository_mock.await_args.kwargs

    assert kwargs["user_id"] == 1
    assert kwargs["start"] == datetime(2024, 1, 1, 0, 0)
    assert kwargs["end"] == datetime(2024, 1, 8, 0, 0)
