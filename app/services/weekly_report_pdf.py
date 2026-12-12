from pathlib import Path
from datetime import date

from jinja2 import Environment, FileSystemLoader
from playwright.async_api import async_playwright
from playwright.sync_api import sync_playwright

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"


def generate_weekly_report_pdf(report):
    env = Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=True
    )

    fields = [
        ("Calories", "calories", "kcal"),
        ("Protein", "protein", "g"),
        ("Carbohydrates", "carbohydrates", "g"),
        ("Fats", "fats", "g"),
    ]

    nutrients = [
        {
            "name": name,
            "average": f"{getattr(report, f'average_{field}'):.2f}",
            "unit": unit,
            "target": (
                f"{getattr(report.targets, field):.2f} {unit}/day"
                if report.targets else "Not configured"
            ),
        }
        for name, field, unit in fields
    ]

    html = env.get_template("weekly_report.html").render(
        report=report,
        nutrients=nutrients,
        report_date=date.today().strftime("%d %B %Y"),
        assessment_label=report.assessment.replace("_", " ").upper(),
    )

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(html, wait_until="networkidle")
        pdf = page.pdf(format="A4", print_background=True)
        browser.close()

    return pdf