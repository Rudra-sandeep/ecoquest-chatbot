from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json
import os
from sqlalchemy.orm import Session
from utils.llm import generate_question, evaluate_answer
from utils.db import get_db, get_or_create_topic_state

app = FastAPI(title="EcoQuest API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Request Models ---
class InitTopicRequest(BaseModel):
    topic: str  # e.g., "solar" or "wind"

class ResetTopicRequest(BaseModel):
    topic: str
    mode: str = "total"  # "total" or "module"

class EvaluationRequest(BaseModel):
    topic: str
    question: str
    correct_answer: str
    user_answer: str

class ProgressUpdateRequest(BaseModel):
    topic: str
    is_correct: bool

class IntentRequest(BaseModel):
    user_text: str

# --- Helper Function ---
def load_knowledge_base(topic: str):
    """Loads the specific JSON knowledge base based on the chosen topic."""
    path = os.path.join("knowledge_base", f"{topic}_knowledge_base.json")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail=f"Knowledge base for topic '{topic}' not found.")
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load knowledge base: {str(e)}")

# --- Endpoints ---

@app.get("/api/state/{topic}")
def get_current_state(topic: str, db: Session = Depends(get_db)):
    """Fetches progress for a specific user-selected topic."""
    state = get_or_create_topic_state(db, topic)
    return {
        "energy_topic": state.energy_topic,
        "current_module_index": state.current_module_index,
        "current_lesson_index": state.current_lesson_index,
        "is_in_revision_mode": state.is_in_revision_mode,
        "failed_lessons": state.failed_lessons
    }

@app.post("/api/state/reset")
def reset_state(req: ResetTopicRequest, db: Session = Depends(get_db)):
    """Resets progress to either absolute step zero or back to the start of the current module."""
    state = get_or_create_topic_state(db, req.topic)
    
    if req.mode == "module":
        state.current_lesson_index = 0
        message = f"Restarted Module {state.current_module_index + 1} from scratch! Let's conquer it this time."
    else:
        state.current_module_index = 0
        state.current_lesson_index = 0
        state.is_in_revision_mode = 0
        state.failed_lessons = ""
        message = f"Reset your entire {req.topic.capitalize()} track back to the very beginning!"
        
    db.commit()
    return {"message": message}

@app.get("/api/course/{topic}")
def get_course_data(topic: str):
    """Returns the full curriculum for a chosen topic."""
    return load_knowledge_base(topic)

@app.post("/api/generate-question")
def api_generate_question(req: InitTopicRequest, db: Session = Depends(get_db)):
    """Grabs active lesson text context and prompts the AI engine."""
    state = get_or_create_topic_state(db, req.topic)
    course = load_knowledge_base(req.topic)
    modules = course.get("modules", [])
    
    try:
        current_module = modules[state.current_module_index]
        submodules = current_module.get("submodules", [])
        current_lesson = submodules[state.current_lesson_index]
        content = current_lesson["content"]
    except IndexError:
        raise HTTPException(status_code=400, detail="Topic completed or invalid index position.")

    return generate_question(content)

@app.post("/api/evaluate-answer")
def api_evaluate_answer(req: EvaluationRequest, db: Session = Depends(get_db)):
    """Evaluates the user's answer and logs mistakes if they get it wrong."""
    result = evaluate_answer(req.question, req.correct_answer, req.user_answer)
    
    if not result.get("is_correct"):
        state = get_or_create_topic_state(db, req.topic)
        current_idx = str(state.current_lesson_index)
        failures = [x for x in state.failed_lessons.split(",") if x]
        if current_idx not in failures:
            failures.append(current_idx)
            state.failed_lessons = ",".join(failures)
            db.commit()
            
    return result

@app.post("/api/state/advance")
def advance_lesson(req: ProgressUpdateRequest, db: Session = Depends(get_db)):
    """Advances the student based on active lesson counts within their topic choice."""
    if not req.is_correct:
        return {"status": "not_advanced", "message": "Answer must be correct to advance."}

    state = get_or_create_topic_state(db, req.topic)
    course = load_knowledge_base(req.topic)
    
    modules = course.get("modules", [])
    current_module = modules[state.current_module_index]
    submodules = current_module.get("submodules", [])
    
    if state.current_lesson_index < len(submodules) - 1:
        state.current_lesson_index += 1
    elif state.current_module_index < len(modules) - 1:
        state.current_module_index += 1
        state.current_lesson_index = 0
    else:
        return {"status": "completed", "message": f"{req.topic.capitalize()} track fully completed!"}
        
    db.commit()
    return {
        "status": "advanced",
        "current_module_index": state.current_module_index,
        "current_lesson_index": state.current_lesson_index
    }

@app.post("/api/intent")
def api_classify_intent(req: IntentRequest):
    """Exposes intent classification to the frontend securely."""
    from utils.intent import classify_intent
    return classify_intent(req.user_text)