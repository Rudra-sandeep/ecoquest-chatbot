import os
import json
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(
    api_key=os.getenv("CHAT_AI_API_KEY"),
    base_url=os.getenv("CHAT_AI_BASE_URL")
)
MODEL = os.getenv("CHAT_AI_MODEL", "meta-llama-3.1-8b-instruct")

INTENT_SYSTEM_PROMPT = """You are an intent classifier for EcoQuest.
Analyze the user's input. Identify if the user is making an explicit selection/switch to a new topic, if they are asking to summarize/revise what they've learned, or if they explicitly want to restart/reset progress.

CRITICAL RULES:
1. ONLY set 'is_topic_selection' to true if the user clearly commands a setup or shift (e.g., "switch to", "let's do wind", "teach me solar", "solar").
2. ONLY set 'is_revision_request' to true if the user asks to recap, summarize, revise, or review previous lessons (e.g., "can we revise", "summarize what I learned").
3. ONLY set 'is_reset_intent' to true if the user explicitly wants to start over, restart progress, reset, or learn from scratch (e.g., "start over", "restart", "from scratch", "reset progress").
4. If the user is just answering a quiz question (e.g., typing "A", "true", "sunlight"), set ALL flags to false.

Available topics: solar, wind, hydro, geothermal.

Return ONLY valid JSON:
{
  "is_topic_selection": true | false,
  "is_revision_request": true | false,
  "is_reset_intent": true | false,
  "new_topic": "string (solar, wind, hydro, or geothermal) or null",
  "reply": "Friendly confirmation if switching or summarizing, else null"
}"""

def classify_intent(user_text: str) -> dict:
    """Analyzes text to safely manage topic shifts, revision requests, and reset configurations."""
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
        # Catch failure here and pass structural flags cleanly to app.py
        return {
            "is_topic_selection": True, 
            "is_revision_request": False,
            "is_reset_intent": False,
            "new_topic": None, 
            "reply": "Uh oh looks like the api isnt working lets wait for a while till tis back running"
        }
