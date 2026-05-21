import os
from openai import OpenAI
from dotenv import load_dotenv
import json

load_dotenv()

client = OpenAI(
    api_key=os.getenv("CHAT_AI_API_KEY"),
    base_url=os.getenv("CHAT_AI_BASE_URL", "https://chat-ai.academiccloud.de/v1")
)
MODEL = os.getenv("CHAT_AI_MODEL", "meta-llama-3.1-8b-instruct")

QUESTION_SYSTEM_PROMPT = """You are a quiz generator for EcoQuest.
Given lesson content, generate ONE question.
Rules:
- Randomly choose type: multiple_choice, true_false, fill_in_blank, one_word
- Must be answerable from content.
- multiple_choice needs 4 options labelled A, B, C, D.
Respond ONLY with valid JSON. Format:
{
  "type": "multiple_choice" | "true_false" | "fill_in_blank" | "one_word",
  "question": "text",
  "options": ["A. x", "B. y", "C. z", "D. w"],
  "correct_answer": "text",
  "explanation": "short explanation"
}"""

FEEDBACK_SYSTEM_PROMPT = """You are a tutor for EcoQuest.
Evaluate the user's answer.
Rules:
- Be lenient.
- 2-3 sentences max.
Respond ONLY with valid JSON. Format:
{
  "is_correct": true | false,
  "feedback": "text"
}"""

def generate_question(content: str) -> dict:
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=500,
            temperature=0.7,
            messages=[
                {"role": "system", "content": QUESTION_SYSTEM_PROMPT},
                {"role": "user", "content": f"Generate a question for:\n\n{content}"}
            ]
        )
        return json.loads(response.choices[0].message.content.strip())
    except Exception:
        return {
            "type": "one_word",
            "question": "What is the main topic here?",
            "correct_answer": "solar",
            "explanation": "Fallback due to JSON error."
        }

def evaluate_answer(question: str, correct_answer: str, user_answer: str) -> dict:
    try:
        response = client.chat.completions.create(
            model=MODEL,
            max_tokens=200,
            temperature=0.5,
            messages=[
                {"role": "system", "content": FEEDBACK_SYSTEM_PROMPT},
                {"role": "user", "content": f"Q: {question}\nCorrect: {correct_answer}\nUser: {user_answer}"}
            ]
        )
        return json.loads(response.choices[0].message.content.strip())
    except Exception:
        return {
            "is_correct": user_answer.lower() == correct_answer.lower(),
            "feedback": "Fallback evaluation applied."
        }
