from __future__ import annotations

import json
import os
import uuid
from typing import Any, Optional, Tuple, Dict

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.schemas import ChatMessageRequest, ProgressResetRequest
from utils.config import get_knowledge_base_path, get_supported_topics
from utils.db import (
    TopicProgressV2,
    get_or_create_progress,
    save_message,
    touch_progress,
)
from utils.intent import classify_intent
from utils.llm import (
    evaluate_answer,
    generate_conversational_reply,
    generate_hint_and_recap,
    generate_rag_answer,
    generate_question,
)
from utils.rag import retrieve_context


def list_topics_service() -> Dict[str, list[str]]:
    return {"topics": get_supported_topics()}


def get_progress_service(db: Session, topic: str, user_id: str) -> dict[str, Any]:
    normalized_topic = topic.lower()
    if normalized_topic not in get_supported_topics():
        raise HTTPException(status_code=404, detail=f"Topic '{normalized_topic}' is not supported.")
    progress = get_or_create_progress(db, user_id, normalized_topic)
    return _state_payload(progress)


def reset_progress_service(db: Session, req: ProgressResetRequest) -> dict[str, Any]:
    topic = req.topic.lower()
    if topic not in get_supported_topics():
        raise HTTPException(status_code=404, detail=f"Topic '{topic}' is not supported.")

    progress = get_or_create_progress(db, req.user_id, topic)
    if req.mode == "module_reset":
        progress.current_lesson_index = 0
        progress.learning_state = "learning"
        progress.last_question = ""
        progress.last_correct_answer = ""
        progress.last_options = "[]"
        progress.last_question_type = ""
        progress.current_question_attempts = 0
        message = f"Module reset complete for {topic.title()}."
    else:
        _reset_track(progress)
        progress.learning_state = "not_started"
        message = f"Track reset complete for {topic.title()}."

    touch_progress(progress)
    db.commit()
    return {"message": message, **_state_payload(progress)}


def chat_message_service(db: Session, req: ChatMessageRequest) -> dict[str, Any]:
    supported_topics = get_supported_topics()
    if not supported_topics:
        raise HTTPException(status_code=500, detail="No topics are available in the knowledge base.")

    user_id = (req.user_id or "beta_user").strip()
    session_id = req.session_id or str(uuid.uuid4())
    user_message = req.message.strip()
    provided_topic = req.topic.lower().strip() if req.topic else None
    mode = (req.mode or "guided").lower().strip()
    if mode not in {"guided", "chat"}:
        mode = "guided"

    save_message(
        db,
        user_id=user_id,
        session_id=session_id,
        topic=provided_topic,
        role="user",
        content=user_message,
    )

    intent = classify_intent(user_message, supported_topics=supported_topics)
    action = intent.get("action", "unknown")
    action_topic = intent.get("topic")
    topic = action_topic or provided_topic

    if action in {"start_topic", "switch_topic"}:
        if not topic:
            raise HTTPException(status_code=400, detail=f"Please choose a topic: {', '.join(supported_topics)}.")
        progress = get_or_create_progress(db, user_id, topic)
        progress.learning_state = "learning" if mode == "guided" else "chat"
        course = _load_course(topic)
        if mode == "chat":
            rag_context = retrieve_context(user_message, topic=topic, k=5)
            rag = generate_rag_answer(
                user_message=f"Give me a strong introduction to {topic} for this learner.",
                topic=topic,
                retrieved_context=rag_context,
                has_pending_question=False,
            )
            reply = (
                f"{intent.get('reply') or f'Switched to {topic.title()} chat mode.'}\n\n"
                f"{rag.get('reply', '')}"
            )
        else:
            next_data = _next_question_for_progress(course, progress)
            question_text = _build_question_text(next_data["question_payload"])
            module_idx = next_data["module_index"]
            lesson_idx = next_data["lesson_index"]
            lesson_title = _get_lesson_title(course, module_idx, lesson_idx)
            reply = (
                f"{intent.get('reply') or f'Starting {topic.title()}.'}\n"
                f"Module {module_idx + 1}, Lesson {lesson_idx + 1}: {lesson_title}\n\n"
                f"{question_text}"
            )
        touch_progress(progress)
        db.commit()
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "question" if mode == "guided" else "chat",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    if not topic:
        if mode == "chat":
            rag_context = retrieve_context(user_message, topic=None, k=5)
            rag = generate_rag_answer(
                user_message=user_message,
                topic=None,
                retrieved_context=rag_context,
                has_pending_question=False,
            )
            reply = rag.get("reply", "Ask me about solar, wind, hydro, or geothermal.")
            return _commit_assistant_response(
                db=db,
                user_id=user_id,
                session_id=session_id,
                topic=None,
                reply=reply,
                payload={
                    "session_id": session_id,
                    "reply": reply,
                    "state": "chat",
                    "next_prompt_type": "chat",
                    "mode": mode,
                    "is_correct": None,
                    "advanced": False,
                    "module_complete": False,
                    "track_complete": False,
                    "revision_pending": False,
                    "topic": None,
                    "current_module_index": 0,
                    "current_lesson_index": 0,
                    "mastery": {
                        "attempt_count": 0,
                        "first_try_correct": False,
                        "revision_cleared": True,
                    },
                },
            )
        reply = "Welcome to EcoQuest beta. Start a topic with `start solar`, `start wind`, `start hydro`, or `start geothermal`."
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=None,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "state": "not_started",
                "next_prompt_type": "command",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                "track_complete": False,
                "revision_pending": False,
                "topic": None,
                "current_module_index": 0,
                "current_lesson_index": 0,
                "mastery": {
                    "attempt_count": 0,
                    "first_try_correct": False,
                    "revision_cleared": True,
                },
            },
        )

    if topic not in supported_topics:
        raise HTTPException(status_code=404, detail=f"Topic '{topic}' is not supported.")

    progress = get_or_create_progress(db, user_id, topic)
    course = _load_course(topic)
    module_idx, lesson_idx = _current_or_revision_position(progress)
    lesson_content = _get_lesson_content(course, module_idx, lesson_idx)
    recap_text = _build_recap(course, progress)
    coaching = generate_hint_and_recap(lesson_content=lesson_content, recap_content=recap_text)

    if action == "reset_module":
        progress.current_lesson_index = 0
        progress.last_question = ""
        progress.last_correct_answer = ""
        progress.last_question_type = ""
        progress.last_options = "[]"
        progress.current_question_attempts = 0
        progress.learning_state = "learning"
        touch_progress(progress)
        db.commit()
        next_data = _next_question_for_progress(course, progress)
        question_text = _build_question_text(next_data["question_payload"])
        reply = _orchestration_reply(
            base=f"Module reset complete for {topic.title()}.",
            next_question=question_text,
        )
        touch_progress(progress)
        db.commit()
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "question",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    if action == "reset_track":
        _reset_track(progress)
        progress.learning_state = "learning"
        next_data = _next_question_for_progress(course, progress)
        question_text = _build_question_text(next_data["question_payload"])
        reply = _orchestration_reply(
            base=f"Track reset complete for {topic.title()}.",
            next_question=question_text,
        )
        touch_progress(progress)
        db.commit()
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "question",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    if action == "recap":
        reply = _orchestration_reply(
            base=coaching.get("recap", recap_text),
            adaptive=coaching.get("adaptive_follow_up"),
        )
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "recap",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    if action == "hint":
        reply = _orchestration_reply(
            base=f"Hint: {coaching.get('hint')}",
            adaptive="Answer when you're ready.",
        )
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "hint",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    if action == "retry":
        if not progress.last_question:
            next_data = _next_question_for_progress(course, progress)
            question_text = _build_question_text(next_data["question_payload"])
        else:
            payload = {
                "question": progress.last_question,
                "type": progress.last_question_type,
                "options": _list_from_json(progress.last_options),
            }
            question_text = _build_question_text(payload)
        reply = _orchestration_reply(
            base="Retrying the current challenge.",
            next_question=question_text,
        )
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "question",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    if mode == "chat" or action in {"chat", "explain_topic"}:
        rag_context = retrieve_context(user_message, topic=topic, k=5)
        rag = generate_rag_answer(
            user_message=user_message,
            topic=topic,
            retrieved_context=rag_context,
            has_pending_question=bool(progress.last_question) and mode == "guided",
        )
        reply = rag.get("reply", "").strip()
        if not reply:
            convo = generate_conversational_reply(
                user_message=user_message,
                topic=topic,
                lesson_content=lesson_content,
                has_pending_question=bool(progress.last_question),
                pending_question=progress.last_question,
            )
            reply = convo.get("reply", "").strip()
        if not reply:
            reply = "I can help with that. Ask me to recap, request a hint, or continue with guided mode."
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "chat",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    # Unknown/no-question fallthrough should start learning rather than hard-failing.
    if not progress.last_question:
        next_data = _next_question_for_progress(course, progress)
        question_text = _build_question_text(next_data["question_payload"])
        reply = _orchestration_reply(
            base=f"Let's continue {topic.title()}.",
            next_question=question_text,
        )
        touch_progress(progress)
        db.commit()
        return _commit_assistant_response(
            db=db,
            user_id=user_id,
            session_id=session_id,
            topic=topic,
            reply=reply,
            payload={
                "session_id": session_id,
                "reply": reply,
                "next_prompt_type": "question",
                "mode": mode,
                "is_correct": None,
                "advanced": False,
                "module_complete": False,
                **_state_payload(progress),
            },
        )

    # Evaluate as an answer by default to keep flow robust.
    progress.current_question_attempts += 1
    result = evaluate_answer(progress.last_question, progress.last_correct_answer, user_message)
    is_correct = bool(result.get("is_correct"))
    feedback = str(result.get("feedback", "")).strip()

    advanced = False
    module_complete = False
    track_complete = False
    next_prompt_type = "feedback"

    if is_correct:
        progress.attempt_count += 1
        progress.first_try_correct = 1 if progress.current_question_attempts == 1 else 0
        lesson_key = _lesson_key(module_idx, lesson_idx)

        if progress.is_in_revision_mode:
            queue = _list_from_json(progress.revision_queue)
            if queue:
                solved = queue.pop(0)
                _remove_failed_lesson(progress, solved)
            progress.revision_queue = _dump_json(queue)
            if queue:
                progress.learning_state = "advanced"
                advanced = True
            else:
                _clear_revision_mode(progress)
                advanced, track_complete = _advance_after_revision(course, progress)
                module_complete = True
        else:
            _remove_failed_lesson(progress, lesson_key)
            advanced, module_complete, track_complete = _advance_normal(course, progress)

        if track_complete:
            reply = _orchestration_reply(
                base=f"Great work. {feedback}",
                adaptive="Track complete. You cleared both learning and revision requirements.",
            )
            progress.last_question = ""
            progress.last_correct_answer = ""
            progress.last_question_type = ""
            progress.last_options = "[]"
            progress.current_question_attempts = 0
            next_prompt_type = "completed"
        else:
            next_data = _next_question_for_progress(course, progress)
            next_question = _build_question_text(next_data["question_payload"])
            reply = _orchestration_reply(
                base=f"Correct. {feedback}",
                adaptive=coaching.get("adaptive_follow_up"),
                next_question=next_question,
            )
            next_prompt_type = "question"
    else:
        lesson_key = _lesson_key(module_idx, lesson_idx)
        if not progress.is_in_revision_mode:
            _record_failed_lesson(progress, lesson_key)
        progress.learning_state = "retry"
        hint = coaching.get("hint") or "Re-read the lesson definition and mechanism."
        reply = _orchestration_reply(
            base=f"Not quite. {feedback}",
            adaptive=f"Hint: {hint}",
        )
        next_prompt_type = "retry"

    touch_progress(progress)
    db.commit()

    return _commit_assistant_response(
        db=db,
        user_id=user_id,
        session_id=session_id,
        topic=topic,
        reply=reply,
        payload={
            "session_id": session_id,
            "reply": reply,
            "next_prompt_type": next_prompt_type,
            "mode": mode,
            "is_correct": is_correct,
            "advanced": advanced,
            "module_complete": module_complete,
            **_state_payload(progress, track_complete=track_complete),
        },
    )


def _commit_assistant_response(
    *,
    db: Session,
    user_id: str,
    session_id: str,
    topic: Optional[str],
    reply: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    save_message(
        db,
        user_id=user_id,
        session_id=session_id,
        topic=topic,
        role="assistant",
        content=reply,
    )
    db.commit()
    return payload


def _load_course(topic: str) -> dict[str, Any]:
    path = str(get_knowledge_base_path(topic))
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Topic '{topic}' is not supported.")
    try:
        with open(path, "r") as file:
            return json.load(file)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to load course for topic '{topic}': {exc}")


def _list_from_json(raw: str) -> list[str]:
    try:
        value = json.loads(raw or "[]")
        if isinstance(value, list):
            return [str(item) for item in value]
    except Exception:
        pass
    return []


def _dump_json(items: list[str]) -> str:
    return json.dumps(items, ensure_ascii=False)


def _lesson_key(module_index: int, lesson_index: int) -> str:
    return f"{module_index}:{lesson_index}"


def _parse_lesson_key(key: str) -> Tuple[int, int]:
    module_index, lesson_index = key.split(":")
    return int(module_index), int(lesson_index)


def _course_shape(course: dict[str, Any]) -> list[dict[str, Any]]:
    modules = course.get("modules", [])
    if not isinstance(modules, list):
        raise HTTPException(status_code=500, detail="Invalid course format: modules must be a list.")
    return modules


def _get_lesson_content(course: dict[str, Any], module_index: int, lesson_index: int) -> str:
    modules = _course_shape(course)
    try:
        module = modules[module_index]
        submodules = module.get("submodules", [])
        lesson = submodules[lesson_index]
        return str(lesson.get("content", "")).strip()
    except Exception:
        raise HTTPException(status_code=400, detail="Course position is invalid.")


def _get_lesson_title(course: dict[str, Any], module_index: int, lesson_index: int) -> str:
    modules = _course_shape(course)
    try:
        module = modules[module_index]
        submodules = module.get("submodules", [])
        lesson = submodules[lesson_index]
        return str(lesson.get("title", f"Lesson {lesson_index + 1}"))
    except Exception:
        return f"Lesson {lesson_index + 1}"


def _is_last_lesson_in_module(course: dict[str, Any], module_index: int, lesson_index: int) -> bool:
    modules = _course_shape(course)
    module = modules[module_index]
    submodules = module.get("submodules", [])
    return lesson_index >= len(submodules) - 1


def _is_last_module(course: dict[str, Any], module_index: int) -> bool:
    modules = _course_shape(course)
    return module_index >= len(modules) - 1


def _build_question_text(question_payload: dict[str, Any]) -> str:
    question = str(question_payload.get("question", "")).strip()
    q_type = question_payload.get("type", "")
    options = question_payload.get("options", []) or []
    if q_type == "multiple_choice" and options:
        question += "\n\n" + "\n".join(options)
    elif q_type == "true_false":
        question += "\n\n(True or False?)"
    return question


def _build_recap(course: dict[str, Any], progress: TopicProgressV2) -> str:
    modules = _course_shape(course)
    module_index = progress.current_module_index
    lesson_index = progress.current_lesson_index

    parts: list[str] = []
    for m_idx in range(0, module_index + 1):
        submodules = modules[m_idx].get("submodules", [])
        limit = len(submodules)
        if m_idx == module_index:
            limit = min(limit, lesson_index + 1)
        for l_idx in range(limit):
            lesson = submodules[l_idx]
            title = lesson.get("title", f"Lesson {l_idx + 1}")
            content = str(lesson.get("content", "")).replace("—", ".")
            sentences = [x.strip() for x in content.split(".") if x.strip()]
            summary = ". ".join(sentences[:2]).strip()
            if summary:
                parts.append(f"- {title}: {summary}.")
    if not parts:
        return "You haven't started this topic yet. Type `start <topic>` to begin."
    return "Here is your recap so far:\n\n" + "\n".join(parts[:12])


def _current_or_revision_position(progress: TopicProgressV2) -> Tuple[int, int]:
    queue = _list_from_json(progress.revision_queue)
    if progress.is_in_revision_mode and queue:
        return _parse_lesson_key(queue[0])
    return progress.current_module_index, progress.current_lesson_index


def _store_question(progress: TopicProgressV2, question_payload: dict[str, Any]):
    progress.last_question = str(question_payload.get("question", ""))
    progress.last_correct_answer = str(question_payload.get("correct_answer", ""))
    progress.last_question_type = str(question_payload.get("type", ""))
    options = question_payload.get("options", []) or []
    progress.last_options = _dump_json([str(item) for item in options])
    progress.current_question_attempts = 0
    progress.learning_state = "awaiting_answer"


def _next_question_for_progress(course: dict[str, Any], progress: TopicProgressV2) -> dict[str, Any]:
    module_index, lesson_index = _current_or_revision_position(progress)
    lesson_content = _get_lesson_content(course, module_index, lesson_index)
    question_payload = generate_question(lesson_content)
    _store_question(progress, question_payload)
    return {
        "question_payload": question_payload,
        "module_index": module_index,
        "lesson_index": lesson_index,
    }


def _state_payload(progress: TopicProgressV2, track_complete: bool = False) -> dict[str, Any]:
    queue = _list_from_json(progress.revision_queue)
    return {
        "topic": progress.topic,
        "current_module_index": progress.current_module_index,
        "current_lesson_index": progress.current_lesson_index,
        "state": progress.learning_state,
        "is_in_revision_mode": bool(progress.is_in_revision_mode),
        "revision_pending": bool(queue),
        "track_complete": track_complete or progress.learning_state == "track_complete",
        "mastery": {
            "attempt_count": progress.attempt_count,
            "first_try_correct": bool(progress.first_try_correct),
            "revision_cleared": bool(progress.revision_cleared),
        },
    }


def _module_failed_lessons(progress: TopicProgressV2, module_index: int) -> list[str]:
    failed = _list_from_json(progress.failed_lessons)
    prefix = f"{module_index}:"
    return [item for item in failed if item.startswith(prefix)]


def _remove_failed_lesson(progress: TopicProgressV2, lesson_key: str):
    failed = _list_from_json(progress.failed_lessons)
    failed = [item for item in failed if item != lesson_key]
    progress.failed_lessons = _dump_json(failed)


def _record_failed_lesson(progress: TopicProgressV2, lesson_key: str):
    failed = _list_from_json(progress.failed_lessons)
    if lesson_key not in failed:
        failed.append(lesson_key)
        progress.failed_lessons = _dump_json(sorted(set(failed)))


def _start_revision_mode(progress: TopicProgressV2, queue: list[str]):
    progress.is_in_revision_mode = 1
    progress.revision_cleared = 0
    progress.revision_queue = _dump_json(queue)
    progress.learning_state = "learning"


def _clear_revision_mode(progress: TopicProgressV2):
    progress.is_in_revision_mode = 0
    progress.revision_queue = _dump_json([])
    progress.revision_cleared = 1


def _advance_after_revision(course: dict[str, Any], progress: TopicProgressV2) -> Tuple[bool, bool]:
    if _is_last_module(course, progress.current_module_index):
        progress.learning_state = "track_complete"
        return False, True

    progress.current_module_index += 1
    progress.current_lesson_index = 0
    progress.learning_state = "advanced"
    progress.attempt_count = 0
    progress.first_try_correct = 0
    return True, False


def _advance_normal(course: dict[str, Any], progress: TopicProgressV2) -> Tuple[bool, bool, bool]:
    # returns: advanced, module_complete, track_complete
    module_index = progress.current_module_index
    lesson_index = progress.current_lesson_index
    module_complete = False

    if not _is_last_lesson_in_module(course, module_index, lesson_index):
        progress.current_lesson_index += 1
        progress.learning_state = "advanced"
        progress.attempt_count = 0
        progress.first_try_correct = 0
        return True, False, False

    module_complete = True
    module_failed = _module_failed_lessons(progress, module_index)
    if module_failed:
        _start_revision_mode(progress, module_failed)
        return True, module_complete, False

    if _is_last_module(course, module_index):
        progress.learning_state = "track_complete"
        return False, module_complete, True

    progress.current_module_index += 1
    progress.current_lesson_index = 0
    progress.learning_state = "advanced"
    progress.attempt_count = 0
    progress.first_try_correct = 0
    return True, module_complete, False


def _orchestration_reply(
    *,
    base: str,
    adaptive: Optional[str] = None,
    next_question: Optional[str] = None,
) -> str:
    parts = [base.strip()]
    if adaptive:
        parts.append(adaptive.strip())
    if next_question:
        parts.append(next_question.strip())
    return "\n\n".join([part for part in parts if part])


def _reset_track(progress: TopicProgressV2):
    progress.current_module_index = 0
    progress.current_lesson_index = 0
    progress.is_in_revision_mode = 0
    progress.failed_lessons = "[]"
    progress.revision_queue = "[]"
    progress.attempt_count = 0
    progress.first_try_correct = 0
    progress.revision_cleared = 1
    progress.last_question = ""
    progress.last_correct_answer = ""
    progress.last_question_type = ""
    progress.last_options = "[]"
    progress.current_question_attempts = 0
