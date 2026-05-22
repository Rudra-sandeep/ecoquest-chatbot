import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("CHAT_AI_API_KEY"),
    base_url=os.getenv("CHAT_AI_BASE_URL")
)
MODEL = os.getenv("CHAT_AI_MODEL")

INTENT_SYSTEM_PROMPT = """You are an intent classifier for EcoQuest.
Analyze the user's input and determine their intent.

Available topics: solar, wind, hydro, geothermal.

Return ONLY valid JSON:
{
  "wants_to_switch": true | false,
  "new_topic": "string (solar, wind, hydro, or geothermal) or null",
  "reply": "A friendly confirmation message if switching (e.g. 'Great choice! Let's switch to wind...'), else null"
}"""

def classify_intent(user_text: str) -> dict:
    """Passes user text to the LLM to detect if they want to switch topics."""
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=150,
            temperature=0.1,
            messages=[
                {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                {"role": "user", "content": user_text}
            ]
        )
        return json.loads(response.choices[0].message.content.strip())
    except Exception:
        # Failsafe if the API drops, assume they are just answering the quiz
        return {"wants_to_switch": False, "new_topic": None, "reply": None}