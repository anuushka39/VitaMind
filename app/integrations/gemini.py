from google import genai
from google.genai import types
from app.core.config import settings
from app.schemas.schemas import MealAnalysisResponse

client = genai.Client(api_key=settings.GEMINI_API_KEY)

async def generate_response(prompt: str) -> str:
    """Generate a normal text response using Gemini."""
    response = await client.aio.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
    return response.text or ""

async def analyze_meal(prompt: str, image_bytes: bytes | None = None, mime_type: str | None = None) -> MealAnalysisResponse:
    """Analyze a meal using text, an image, or both."""
    contents = [prompt]
    if image_bytes is not None:
        if not mime_type:
            raise ValueError("Image MIME type is required.")
        contents.append(
            types.Part.from_bytes(
                data=image_bytes,
                mime_type=mime_type
            )
        )
    analysis_prompt = """
    Analyze the food provided by the user.
    Identify the food items and estimate their quantities
    and nutritional values.
    Return realistic estimates for:
    - Calories
    - Protein
    - Carbohydrates
    - Fats
    Provide nutritional values for individual items
    and calculate the overall meal totals.
    Do not invent precise quantities when they cannot
    be determined. Mention uncertainty in the notes.
    If the food cannot be identified, explain that
    in the notes rather than inventing nutritional data.
    User's request:
    """ + prompt
    contents[0] = analysis_prompt
    response = await client.aio.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=contents,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=MealAnalysisResponse,
            temperature=0.2
        )
    )
    if response.parsed is not None:
        return MealAnalysisResponse.model_validate(response.parsed)
    if not response.text:
        raise ValueError("Gemini returned an empty response.")
    return MealAnalysisResponse.model_validate_json(response.text)


import json

from app.schemas.schemas import WeeklyNutritionAIResponse


async def generate_weekly_nutrition_insights(report_data: dict,) -> WeeklyNutritionAIResponse:
    prompt = f"""
You are VitaMind, a careful and practical nutrition assistant.
Analyze the user's weekly nutrition report.

USER DATA:
{json.dumps(report_data, ensure_ascii=False, default=str)}

INSTRUCTIONS:
1. Base your assessment only on the provided meal data and configured
   nutrition targets.
2. If the available data is insufficient to assess nutritional adequacy,
   return assessment as "insufficient_data".
   Never assume missing nutrition values are zero.
3. If the logged intake is reasonably aligned with the configured targets
   and the data is sufficiently complete, return assessment as "good".
   Clearly tell the user that their nutrition looks good.
4. If there are meaningful nutritional gaps, return
   assessment as "needs_improvement".
5. Recommend foods that can help address the identified gaps.
6. Consider the user's region, country, dietary pattern, allergies,
   and dietary restrictions.
7. Prefer familiar, affordable and locally available foods.
   For example, for an Indian vegetarian user, suitable options might
   include dal, chana, rajma, curd, paneer, soy chunks, ragi,
   seasonal vegetables or other relevant regional foods.
8. Do not recommend foods that conflict with allergies or restrictions.
9. Do not invent exact nutritional values or claim that a food will
   fulfil a precise quantity of a nutrient unless that information
   is provided in the input.
10. Do not prescribe medical diets, diagnose deficiencies, or recommend
    supplements or medication.
11. Keep the report friendly, concise and practical.
12. If targets are not configured, do not claim that the user's diet
    meets their nutritional requirements.
Return a structured assessment and useful recommendations.
"""
    response = await client.aio.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=WeeklyNutritionAIResponse,
            temperature=0.2,
        ),
    )
    if response.parsed is not None:
        return WeeklyNutritionAIResponse.model_validate(response.parsed)
    if not response.text:
        raise ValueError("Gemini returned an empty weekly report.")
    return WeeklyNutritionAIResponse.model_validate_json(response.text)
