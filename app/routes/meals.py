from datetime import date
from fastapi import APIRouter, Query, status, File, Form, UploadFile
from datetime import datetime, date
from typing import Annotated

from app.database.dependencies import DbSession
from app.schemas.schemas import MealCreate, MealResponse, MealDailySummary, WeeklyNutritionReport
from app.services.meals import MealService

from app.services.weekly_reports import WeeklyReportService

from io import BytesIO

from fastapi.responses import StreamingResponse

from app.services.weekly_report_pdf import generate_weekly_report_pdf
from starlette.concurrency import run_in_threadpool

router = APIRouter(prefix="/meals", tags=["Meals"])

# Create a meal
@router.post("/", response_model=MealResponse, status_code=status.HTTP_201_CREATED,)
async def create_meal(data: MealCreate, db: DbSession):
    return await MealService.create_meal(db, data)

# Get a meal by ID
@router.get("/{meal_id}", response_model=MealResponse)
async def get_meal(meal_id: int, db: DbSession):
    return await MealService.get_meal(db, meal_id)

# Get meals for a user
@router.get("/", response_model=list[MealResponse])
async def get_meals(user_id: int, db: DbSession, limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0),):
    return await MealService.get_user_meals(db, user_id, limit, offset)

# Daily nutrition summary
@router.get("/daily-summary/{user_id}", response_model=MealDailySummary)
async def get_daily_summary(user_id: int, day: date, db: DbSession):
    return await MealService.get_daily_summary(db, user_id, day)


# Analyze food image and save meal
@router.post("/analyze", response_model=MealResponse, status_code=status.HTTP_201_CREATED)
async def analyze_and_create_meal(db: DbSession, user_id: int = Form(...), prompt: str = Form(default="Identify the food and estimate its nutritional values."), image: UploadFile | None = File(default=None),):
    image_bytes = None
    mime_type = None
    if image is not None:
        image_bytes = await image.read()
        mime_type = image.content_type
    return await MealService.analyze_and_create_meal(db=db, user_id=user_id, prompt=prompt, image_bytes=image_bytes, mime_type=mime_type)


@router.get( "/weekly-report/{user_id}", response_model=WeeklyNutritionReport,)
async def get_weekly_report( user_id: int, db: DbSession, week_start: Annotated[
        date | None,
        Query(
            description=(
                "Monday starting the report week. "
                "Defaults to the previous completed week."
            )
        ),
    ] = None,
):
    return await WeeklyReportService.get_weekly_report(db=db, user_id=user_id, week_start=week_start,)


@router.get("/weekly-report/{user_id}/pdf")
async def download_weekly_report_pdf(user_id: int, db: DbSession, week_start: Annotated[
        date | None,
        Query(description="Monday starting the report week. Defaults to the previous completed week."),
    ] = None,
):
    report = await WeeklyReportService.get_weekly_report(db=db, user_id=user_id, week_start=week_start,)
    pdf_bytes = await run_in_threadpool(generate_weekly_report_pdf, report)
    filename = (
        f"vitamind_weekly_report_"
        f"{report.week_start}_{report.week_end}.pdf"
    )
    return StreamingResponse( BytesIO(pdf_bytes), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{filename}"'},)

