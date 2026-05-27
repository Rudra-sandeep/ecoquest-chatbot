from __future__ import annotations

import json
import os
import re
from typing import Any
from utils.config import is_api_configured, get_supported_topics

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

client = (
    OpenAI(
        api_key=os.getenv("CHAT_AI_API_KEY"),
        base_url=os.getenv("CHAT_AI_BASE_URL"),
    )
    if OpenAI is not None
    else None
)
MODEL = os.getenv("CHAT_AI_MODEL", "meta-llama-3.1-8b-instruct")

INTENT_SYSTEM_PROMPT = """You classify one user message for an educational chatbot.
Return ONLY valid JSON:
{
  "action": "start_topic|switch_topic|reset_module|reset_track|recap|hint|retry|answer|chat|explain_topic|unknown",
  "topic": "supported topic string or null",
  "reply": "optional short string or null"
}

Rules:
- "start <topic>" or "switch <topic>" should map to start_topic/switch_topic.
- "reset module" and "reset track" must map exactly.
- "recap", "summary", "review what I learned" => recap.
- "hint", "give me a hint" => hint.
- "retry" => retry.
- greetings/small-talk (`hi`, `how are you`) => chat.
- explain requests (`tell me more`, `explain this`, `i want to know more`) => explain_topic if a topic is present, else chat.
- If it looks like quiz answer text (single word, true/false, A/B/C/D, short phrase), use answer.
- If unsure, use unknown.
"""


def _find_topic(text: str, supported_topics: list[str]) -> str | None:
    for topic in supported_topics:
        if re.search(rf"\b{re.escape(topic)}\b", text):
            return topic
    aliases = {
        "hydropower": "hydro",
        "water power": "hydro",
        "pv": "solar",
        "photovoltaic": "solar",
        "turbines": "wind",
    }
    for key, value in aliases.items():
        if re.search(rf"\b{re.escape(key)}\b", text) and value in supported_topics:
            return value
    return None


def _looks_like_answer(text: str) -> bool:
    trimmed = text.strip().lower()
    if trimmed in {"a", "b", "c", "d", "true", "false"}:
        return True
    # Keep free-text answers, but avoid misclassifying normal conversational prompts.
    if len(trimmed.split()) <= 3 and len(trimmed) <= 28:
        if any(
            phrase in trimmed
            for phrase in [
                "how are",
                "what is",
                "who are",
                "can you",
                "tell me",
                "i want",
                "more about",
                "explain",
                "hello",
                "hi",
                "hey",
            ]
        ):
            return False
        return bool(re.fullmatch(r"[a-z0-9\-\s\.]+", trimmed))
    return False


def _classify_intent_local(user_text: str, supported_topics: list[str]) -> dict[str, Any]:
    text = user_text.lower().strip()
    topic = _find_topic(text, supported_topics)

    if text.startswith("start ") and topic:
        return {"action": "start_topic", "topic": topic, "reply": f"Starting {topic.title()}."}
    if text.startswith("switch ") and topic:
        return {"action": "switch_topic", "topic": topic, "reply": f"Switching to {topic.title()}."}
    if text in {"reset module", "/reset module"}:
        return {"action": "reset_module", "topic": None, "reply": None}
    if text in {"reset track", "/reset track", "start over", "from scratch"}:
        return {"action": "reset_track", "topic": None, "reply": None}
    if any(word in text for word in ["recap", "summary", "summarize", "review"]):
        return {"action": "recap", "topic": None, "reply": None}
    if "hint" in text:
        return {"action": "hint", "topic": None, "reply": None}
    if text == "retry":
        return {"action": "retry", "topic": None, "reply": None}
    if any(
        phrase in text
        for phrase in ["tell me more", "know more", "explain this", "explain that", "more about"]
    ):
        return {
            "action": "explain_topic" if topic else "chat",
            "topic": topic,
            "reply": None,
        }
    if text in {"hi", "hello", "hey"} or any(
        phrase in text for phrase in ["how are you", "what can you do", "help me"]
    ):
        return {"action": "chat", "topic": topic, "reply": None}
    if topic and any(cmd in text for cmd in ["start", "switch", "learn", "study", "explore"]):
        return {"action": "start_topic", "topic": topic, "reply": f"Starting {topic.title()}."}
    if _looks_like_answer(text):
        return {"action": "answer", "topic": None, "reply": None}
    if topic and any(phrase in text for phrase in ["about", "explain", "difference", "what is"]):
        return {"action": "explain_topic", "topic": topic, "reply": None}
    return {"action": "chat", "topic": topic, "reply": None}


def classify_intent(user_text: str, supported_topics: list[str] | None = None) -> dict[str, Any]:
    topics = supported_topics or get_supported_topics()
    local = _classify_intent_local(user_text, topics)
    if not is_api_configured() or client is None:
        return local
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=120,
            temperature=0.1,
            messages=[
                {"role": "system", "content": INTENT_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Supported topics: {', '.join(topics)}\nMessage: {user_text}",
                },
            ],
        )
        payload = json.loads(response.choices[0].message.content.strip())
        action = payload.get("action")
        if action not in {
            "start_topic",
            "switch_topic",
            "reset_module",
            "reset_track",
            "recap",
            "hint",
            "retry",
            "answer",
            "chat",
            "explain_topic",
            "unknown",
        }:
            return local
        topic = payload.get("topic")
        if topic and topic not in topics:
            topic = _find_topic(topic.lower(), topics)
        return {"action": action, "topic": topic, "reply": payload.get("reply")}
    except Exception:
        return local
