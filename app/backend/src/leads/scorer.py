"""AI-enhanced lead scoring using OpenAI-compatible API."""

import logging

from openai import AsyncOpenAI

from ..config import settings

logger = logging.getLogger(__name__)

SCORING_PROMPT = """You are an arbitrage opportunity analyst for second-hand goods on Xianyu (Goofish).

Evaluate this product listing for resale potential. Consider:
1. Opportunity Size: Is there a meaningful price spread? Is there market demand?
2. Risk: Could the item be fake/defective? How fast can it sell? Price volatility?
3. Capital Efficiency: How much capital is locked up? What's the turnover time?

Product:
- Title: {title}
- Price: ¥{price}
- Description: {description}
- Seller: {seller_name}
- Want Count: {want_count}
- Category: {category}

Respond in JSON format:
{{
  "recommendation": "buy" | "skip" | "watch",
  "confidence": 0.0-1.0,
  "estimated_resale_price": number,
  "opportunity_score": 1-10,
  "risk_score": 1-10,
  "capital_score": 1-10,
  "reasoning": "brief explanation"
}}"""


async def ai_score_product(product_data: dict, category_name: str = "") -> dict | None:
    if not settings.openai_api_key:
        return None

    client = AsyncOpenAI(
        api_key=settings.openai_api_key,
        base_url=settings.openai_base_url,
    )

    prompt = SCORING_PROMPT.format(
        title=product_data.get("title", ""),
        price=product_data.get("price", 0),
        description=product_data.get("description", ""),
        seller_name=product_data.get("seller_name", ""),
        want_count=product_data.get("want_count", 0),
        category=category_name,
    )

    try:
        response = await client.chat.completions.create(
            model=settings.openai_model_name,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.3,
        )

        import json
        return json.loads(response.choices[0].message.content)
    except Exception as e:
        logger.error("AI scoring failed: %s", e)
        return None
