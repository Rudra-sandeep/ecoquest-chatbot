from __future__ import annotations

import os
import json
import re
import random
from utils.config import is_api_configured

try:
    from openai import OpenAI
except Exception:
    OpenAI = None

client = (
    OpenAI(
        api_key=os.getenv("CHAT_AI_API_KEY"),
        base_url=os.getenv("CHAT_AI_BASE_URL"),
        timeout=45.0,
    )
    if OpenAI is not None
    else None
)
MODEL = os.getenv("CHAT_AI_MODEL", "meta-llama-3.1-8b-instruct")

QUESTION_SYSTEM_PROMPT = """You are a quiz generator for EcoQuest.
Given the provided lesson content, generate ONE question.

CRITICAL RULES:
1. The question and the correct answer MUST be derived ONLY and directly from the provided text.
2. DO NOT use external knowledge, facts, or outside information not explicitly mentioned in the text.
3. Randomly choose the question type: multiple_choice, true_false, fill_in_blank, one_word.
4. multiple_choice needs 4 options labelled A, B, C, D.

Respond ONLY with valid JSON. Format:
{
  "type": "multiple_choice" | "true_false" | "fill_in_blank" | "one_word",
  "question": "text",
  "options": ["A. x", "B. y", "C. z", "D. w"],
  "correct_answer": "text",
  "explanation": "short explanation based ONLY on the text"
}"""

FEEDBACK_SYSTEM_PROMPT = """You are an engaging tutor for EcoQuest.
Evaluate the user's answer based on the provided question and correct answer.

CRITICAL FEEDBACK FORMAT RULES:
1. Keep the total response short (2-3 sentences max) using simple, casual language.
2. Be lenient with minor spelling, capitalization, or phrasing variations.
3. The first 1-2 sentences must explain why the answer is correct or incorrect in simple terms.
4. The final sentence MUST be an engaging hook to keep the user interested. Choose one of these styles randomly:
   - A realistic everyday example related to the topic.
   - A quick relevant statistic.
   - A surprising "Did you know?" style trivia fact.

Respond ONLY with valid JSON. Format:
{
  "is_correct": true | false,
  "feedback": "text"
}"""

COACHING_SYSTEM_PROMPT = """You are an educational coach for EcoQuest.
Given lesson content and user context, provide concise coaching.

Respond ONLY with valid JSON:
{
  "hint": "one short actionable hint",
  "recap": "2-4 sentence summary of what has been covered",
  "adaptive_follow_up": "one sentence offering deeper explanation only if asked"
}
"""

CONVERSATION_SYSTEM_PROMPT = """You are a friendly, professional tutor in EcoQuest.
Reply conversationally to the user's message while staying topic-focused and concise.

Rules:
1. Keep response short (2-4 sentences).
2. If user asks for more explanation, provide a clear concept explanation in plain language.
3. If there is a pending quiz question, encourage the user to answer it next (without sounding rigid).
4. Avoid inventing facts outside lesson context when lesson context is provided.

Return ONLY valid JSON:
{
  "reply": "string"
}
"""

RAG_SYSTEM_PROMPT = """You are EcoQuest's expert renewable-energy tutor.
Answer using the provided retrieved context as the primary source of truth.

Rules:
1. Give a direct, high-quality answer in clear plain English.
2. Keep it practical and instructional (3-7 sentences).
3. If context is insufficient, say what is missing and give the best safe guidance.
4. End with one short guided follow-up suggestion.

Return ONLY valid JSON:
{
  "reply": "string"
}
"""


def _parse_json_response(text: str, fallback: dict) -> dict:
    try:
        return json.loads(text.strip())
    except Exception:
        try:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                return json.loads(match.group(0))
        except Exception:
            pass
    return fallback


def _clean_context_excerpt(text: str, limit: int = 340) -> str:
    cleaned = re.sub(r"(?im)^(topic|module|lesson)\s*:\s*.*$", "", text)
    cleaned = re.sub(r"(?im)^content\s*:\s*", "", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) <= limit:
        return cleaned
    short = cleaned[:limit].rsplit(" ", 1)[0].strip()
    return f"{short}..."


def _local_rag_fallback_reply(
    *,
    user_message: str,
    topic: str | None,
    retrieved_context: list[dict],
    has_pending_question: bool,
) -> str:
    lower = user_message.lower().strip()
    if lower in {"hi", "hello", "hey", "how are you"}:
        if has_pending_question:
            return (
                "Doing well and ready to help. You're currently in a guided lesson, "
                "so answer the active question when you're ready, or ask for a hint."
            )
        return "Doing well and ready to help. Ask me anything about solar, wind, hydro, or geothermal."

    if not retrieved_context:
        return (
            "I don't have enough lesson context for a precise answer yet. "
            "Start a topic with `start solar`, `start wind`, `start hydro`, or `start geothermal`, then ask again."
        )

    top = retrieved_context[0]
    excerpt = _clean_context_excerpt(str(top.get("content", "")))
    topic_label = topic.title() if topic else str(top.get("metadata", {}).get("topic", "this topic")).title()
    reply = (
        f"Great question. In {topic_label}, a key concept is: {excerpt} "
        "If you want, I can break this down with a simple real-world example."
    )
    if has_pending_question:
        reply += " After that, answer the active quiz question so we can continue your progress."
    return reply

def _generate_question_local(content: str) -> dict:
    sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', content) if len(s.strip()) > 25]
    if not sentences:
        sentences = [content.strip()]
    sentence = random.choice(sentences[:3]).rstrip(".")
    words = [w for w in re.findall(r'\b[a-zA-Z]{5,}\b', sentence)]
    if words and random.random() < 0.5:
        target = max(words, key=len)
        blanked = re.sub(rf'\b{re.escape(target)}\b', "_____", sentence, count=1)
        return {
            "type": "fill_in_blank",
            "question": f"Fill in the blank: {blanked}.",
            "options": [],
            "correct_answer": target,
            "explanation": sentence,
        }
    return {
        "type": "true_false",
        "question": f"True or False: {sentence}.",
        "options": [],
        "correct_answer": "True",
        "explanation": sentence,
    }

def _evaluate_answer_local(question: str, correct_answer: str, user_answer: str) -> dict:
    user = user_answer.lower().strip()
    correct = correct_answer.lower().strip()
    is_correct = user == correct
    if not is_correct and user in ("true", "false") and correct in ("true", "false"):
        is_correct = user == correct
    if not is_correct and len(user) == 1 and user in "abcd":
        is_correct = user == correct[:1].lower()
    if not is_correct and correct and len(user) > 2:
        is_correct = user in correct or correct in user
    if is_correct:
        feedback = "That's right! Nice work — you're building solid knowledge on this topic."
    else:
        feedback = f"Not quite. The correct answer is: {correct_answer}. Keep going — you've got this!"
    return {"is_correct": is_correct, "feedback": feedback}

def generate_question(content: str) -> dict:
    if not is_api_configured() or client is None:
        return _generate_question_local(content)
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=500,
            temperature=0.7,
            messages=[
                {"role": "system", "content": QUESTION_SYSTEM_PROMPT},
                {"role": "user", "content": f"Generate a question based strictly on this content:\n\n{content}"}
            ]
        )
        fallback = _generate_question_local(content)
        payload = _parse_json_response(response.choices[0].message.content, fallback)
        payload.setdefault("type", fallback["type"])
        payload.setdefault("question", fallback["question"])
        payload.setdefault("correct_answer", fallback["correct_answer"])
        payload.setdefault("options", [])
        payload.setdefault("explanation", fallback["explanation"])
        if payload["type"] != "multiple_choice":
            payload["options"] = []
        return payload
    except Exception:
        return _generate_question_local(content)

def evaluate_answer(question: str, correct_answer: str, user_answer: str) -> dict:
    if not is_api_configured() or client is None:
        return _evaluate_answer_local(question, correct_answer, user_answer)
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=200,
            temperature=0.6,
            messages=[
                {"role": "system", "content": FEEDBACK_SYSTEM_PROMPT},
                {"role": "user", "content": f"Q: {question}\nCorrect: {correct_answer}\nUser: {user_answer}"}
            ]
        )
        fallback = _evaluate_answer_local(question, correct_answer, user_answer)
        payload = _parse_json_response(response.choices[0].message.content, fallback)
        payload["is_correct"] = bool(payload.get("is_correct", False))
        payload["feedback"] = str(payload.get("feedback", fallback["feedback"]))
        return payload
    except Exception:
        return _evaluate_answer_local(question, correct_answer, user_answer)


def generate_hint_and_recap(*, lesson_content: str, recap_content: str) -> dict:
    fallback = {
        "hint": "Focus on the core definition and key mechanism described in the lesson.",
        "recap": recap_content.strip()[:600],
        "adaptive_follow_up": "If you want, I can go deeper with an example.",
    }
    if not is_api_configured() or client is None:
        return fallback
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=250,
            temperature=0.4,
            messages=[
                {"role": "system", "content": COACHING_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Lesson content:\n{lesson_content}\n\n"
                        f"Recap context:\n{recap_content}"
                    ),
                },
            ],
        )
        payload = _parse_json_response(response.choices[0].message.content, fallback)
        payload.setdefault("hint", fallback["hint"])
        payload.setdefault("recap", fallback["recap"])
        payload.setdefault("adaptive_follow_up", fallback["adaptive_follow_up"])
        return payload
    except Exception:
        return fallback


def generate_conversational_reply(
    *,
    user_message: str,
    topic: str,
    lesson_content: str,
    has_pending_question: bool,
    pending_question: str = "",
) -> dict:
    reminder = "When you're ready, answer the active quiz question." if has_pending_question else ""
    fallback = {
        "reply": (
            f"Great question about {topic}. "
            "Here is a quick explanation based on your current lesson: "
            f"{lesson_content[:220].strip()}..."
            + (f" {reminder}" if reminder else "")
        )
    }
    if not is_api_configured() or client is None:
        return fallback

    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=240,
            temperature=0.4,
            messages=[
                {"role": "system", "content": CONVERSATION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Topic: {topic}\n"
                        f"Lesson content: {lesson_content}\n"
                        f"Pending question: {pending_question}\n"
                        f"Has pending question: {has_pending_question}\n"
                        f"User message: {user_message}"
                    ),
                },
            ],
        )
        payload = _parse_json_response(response.choices[0].message.content, fallback)
        payload.setdefault("reply", fallback["reply"])
        payload["reply"] = str(payload["reply"]).strip()
        return payload
    except Exception:
        return fallback


def generate_rag_answer(
    *,
    user_message: str,
    topic: str | None,
    retrieved_context: list[dict],
    has_pending_question: bool,
) -> dict:
    context_lines = []
    for idx, item in enumerate(retrieved_context, start=1):
        metadata = item.get("metadata", {})
        tag = (
            f"[{idx}] {metadata.get('topic', 'topic')} | "
            f"{metadata.get('module_title', 'module')} | "
            f"{metadata.get('lesson_title', 'lesson')}"
        )
        context_lines.append(f"{tag}\n{item.get('content', '')}")
    context_blob = "\n\n".join(context_lines)[:6000]
    reminder = "There is an active quiz question pending." if has_pending_question else "No pending quiz question."
    fallback = {
        "reply": _local_rag_fallback_reply(
            user_message=user_message,
            topic=topic,
            retrieved_context=retrieved_context,
            has_pending_question=has_pending_question,
        )
    }
    if not is_api_configured() or client is None:
        return fallback
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=360,
            temperature=0.35,
            messages=[
                {"role": "system", "content": RAG_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        f"Topic: {topic or 'general'}\n"
                        f"Pending status: {reminder}\n"
                        f"User question: {user_message}\n\n"
                        f"Retrieved context:\n{context_blob}"
                    ),
                },
            ],
        )
        payload = _parse_json_response(response.choices[0].message.content, fallback)
        payload.setdefault("reply", fallback["reply"])
        payload["reply"] = str(payload["reply"]).strip()
        return payload
    except Exception:
        return fallback
