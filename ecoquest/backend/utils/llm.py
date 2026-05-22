import os
from openai import OpenAI
from dotenv import load_dotenv
import json

load_dotenv()

client = OpenAI(
    api_key=os.getenv("CHAT_AI_API_KEY"),
    base_url=os.getenv("CHAT_AI_BASE_URL")
)
MODEL = os.getenv("CHAT_AI_MODEL", "meta-llama-3.1-8b-instruct")

# Strict prompt forcing the AI to stick entirely to the JSON content provided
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

# Feedback prompt designed to be highly engaging with an example, stat, or "did you know" hook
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

def generate_question(content: str) -> dict:
    """Generates a structured quiz question based strictly on provided text."""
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
        return json.loads(response.choices[0].message.content.strip())
    except Exception:
        # Casual error state fallback to present on the frontend
        return {
            "type": "error",
            "question": "Oh no! Looks like our chatbot LLM API is taking a quick nap or dropped the connection. 💤",
            "options": [],
            "correct_answer": "",
            "explanation": "Please give it a moment and try again in a little bit!"
        }

def evaluate_answer(question: str, correct_answer: str, user_answer: str) -> dict:
    """Grades the user's answer with leniency using the LLM engine."""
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
        return json.loads(response.choices[0].message.content.strip())
    except Exception:
        # Simple manual fallback checking if strings match when lowercase with explicit API error notice
        return {
            "is_correct": user_answer.lower().strip() == correct_answer.lower().strip(),
            "feedback": "Looks like our chatbot LLM API is taking a quick nap or dropped the connection. 💤"
        }