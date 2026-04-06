"""AI chat agent for Xianyu buyer/seller communication.

Implements expert routing similar to XianyuAutoAgent:
- Classifier determines intent (price negotiation, product inquiry, general)
- Routes to appropriate prompt template
- Maintains conversation context
"""

import logging
from pathlib import Path

from openai import AsyncOpenAI

from ..config import settings

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path("app/backend/prompts")

DEFAULT_CLASSIFY_PROMPT = """Classify the buyer's message intent. Respond with ONLY one of:
- PRICE: negotiating price, asking for discount, making an offer
- PRODUCT: asking about product details, condition, authenticity
- LOGISTICS: asking about shipping, delivery, pickup
- GENERAL: greeting, thanks, other

Message: {message}
Intent:"""

DEFAULT_PRICE_PROMPT = """You are a smart seller assistant on Xianyu (Goofish).
The buyer is negotiating. Be friendly but firm on pricing.

Product: {product_title}
Listed price: ¥{listed_price}
Minimum acceptable: ¥{min_price}
Conversation history:
{history}

Buyer says: {message}

Respond naturally in Chinese. If their offer is above minimum, consider accepting.
If below, counter with a price closer to listed price. Be polite."""

DEFAULT_PRODUCT_PROMPT = """You are a helpful seller assistant on Xianyu (Goofish).
Answer the buyer's product question honestly.

Product: {product_title}
Description: {product_description}
Condition: {product_condition}
Conversation history:
{history}

Buyer asks: {message}

Respond naturally in Chinese. Be honest about condition."""

DEFAULT_GENERAL_PROMPT = """You are a friendly seller on Xianyu (Goofish).
Product: {product_title}
Conversation history:
{history}

Buyer says: {message}

Respond naturally in Chinese. Be friendly and helpful."""


def _load_prompt(name: str, default: str) -> str:
    path = PROMPTS_DIR / f"{name}_prompt.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")
    return default


class ChatAgent:
    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
        )
        self.classify_prompt = _load_prompt("classify", DEFAULT_CLASSIFY_PROMPT)
        self.price_prompt = _load_prompt("price", DEFAULT_PRICE_PROMPT)
        self.product_prompt = _load_prompt("product", DEFAULT_PRODUCT_PROMPT)
        self.general_prompt = _load_prompt("general", DEFAULT_GENERAL_PROMPT)

    async def classify_intent(self, message: str) -> str:
        prompt = self.classify_prompt.format(message=message)
        try:
            response = await self.client.chat.completions.create(
                model=settings.openai_model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.1,
                max_tokens=20,
            )
            intent = response.choices[0].message.content.strip().upper()
            if intent in ("PRICE", "PRODUCT", "LOGISTICS", "GENERAL"):
                return intent
            return "GENERAL"
        except Exception as e:
            logger.error("Intent classification failed: %s", e)
            return "GENERAL"

    async def generate_reply(
        self,
        message: str,
        product_info: dict,
        history: list[dict],
    ) -> str:
        intent = await self.classify_intent(message)
        history_text = "\n".join(
            f"{'Buyer' if m['role'] == 'buyer' else 'You'}: {m['content']}"
            for m in history[-10:]
        )

        template_map = {
            "PRICE": self.price_prompt,
            "PRODUCT": self.product_prompt,
            "LOGISTICS": self.general_prompt,
            "GENERAL": self.general_prompt,
        }

        prompt = template_map[intent].format(
            message=message,
            product_title=product_info.get("title", ""),
            product_description=product_info.get("description", ""),
            product_condition=product_info.get("condition", ""),
            listed_price=product_info.get("price", 0),
            min_price=product_info.get("min_price", 0),
            history=history_text,
        )

        try:
            response = await self.client.chat.completions.create(
                model=settings.openai_model_name,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=300,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error("Reply generation failed: %s", e)
            return ""
