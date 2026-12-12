
from datetime import date
from types import SimpleNamespace
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services.weekly_report_pdf import generate_weekly_report_pdf


# Fake report data — no database required
report = SimpleNamespace(
    user_id=1,
    week_start=date(2026, 12, 7),
    week_end=date(2026, 12, 12),

    meal_count=18,
    days_logged=6,

    total_calories=12600,
    total_protein=390,
    total_carbohydrates=1500,
    total_fats=420,

    average_calories=2100,
    average_protein=65,
    average_carbohydrates=250,
    average_fats=70,

    data_coverage={
        "calories": 100,
        "protein": 100,
        "carbohydrates": 100,
        "fats": 100,
    },

    targets=SimpleNamespace(
        calories=2000,
        protein=75,
        carbohydrates=250,
        fats=65,
    ),

    assessment="needs_improvement",

    summary=(
        "Your calorie and carbohydrate intake is close to target, "
        "but protein intake needs improvement."
    ),

    strengths=[
        "Carbohydrate intake is aligned with your target.",
    ],

    recommendations=[
        SimpleNamespace(
            nutrient_gap="protein",
            foods=["Paneer", "Dal", "Greek yogurt"],
            reason="These foods can help increase daily protein intake.",
        )
    ],
)

pdf = generate_weekly_report_pdf(report)

output = Path("weekly_report_preview.pdf")
output.write_bytes(pdf)

print(f"PDF generated: {output.resolve()}")
