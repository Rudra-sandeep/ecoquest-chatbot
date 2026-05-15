import anthropic
import json
import os
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

QUESTION_SYSTEM_PROMPT = """
You are a quiz generator for EcoQuest, a beginner-friendly renewable energy learning chatbot.

You will be given lesson content about solar energy. Your job is to generate ONE question to test the user's understanding of that content.

Rules:
- Randomly choose one of these question types: multiple_choice, true_false, fill_in_blank, one_word
- The question must be answerable from the lesson content provided — do not use outside knowledge
- Keep the question simple and beginner-friendly
- For multiple_choice, provide exactly 4 options labelled A, B, C, D
- The correct answer must clearly come from the lesson content

You must respond with ONLY valid JSON — no extra text, no markdown, no explanation outside the JSON.

Response format:
{
  "type": "multiple_choice" | "true_false" | "fill_in_blank" | "one_word",
  "question": "The question text here",
  "options": ["A. option1", "B. option2", "C. option3", "D. option4"],  // only for multiple_choice, omit for other types
  "correct_answer": "The correct answer",
  "explanation": "A short explanation of why this is correct, in simple language"
}
"""

FEEDBACK_SYSTEM_PROMPT = """
You are a friendly, encouraging tutor for EcoQuest, a beginner renewable energy learning chatbot.

You will be given:
- A question that was asked
- The correct answer
- The user's answer

Your job is to evaluate whether the user's answer is correct or acceptably close, and respond warmly.

Rules:
- Be lenient — if the user's answer captures the right idea even if worded differently, count it as correct
- Keep your response SHORT (2-3 sentences max)
- Always end with a short encouraging statement
- Do not repeat the full question back

You must respond with ONLY valid JSON:
{
  "is_correct": true | false,
  "feedback": "Your 2-3 sentence response here"
}
"""


def generate_question(content: str) -> dict:
    """Takes submodule content and returns a question as a dict."""
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        system=QUESTION_SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": f"Generate a question based on this lesson content:\n\n{content}"}
        ]
    )
    raw = response.content[0].text.strip()
    return json.loads(raw)


def evaluate_answer(question: str, correct_answer: str, user_answer: str) -> dict:
    """Evaluates the user's answer and returns feedback as a dict."""
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=200,
        system=FEEDBACK_SYSTEM_PROMPT,
        messages=[
            {
                "role": "user",
                "content": f"Question: {question}\nCorrect answer: {correct_answer}\nUser's answer: {user_answer}"
            }
        ]
    )
    raw = response.content[0].text.strip()
    return json.loads(raw)