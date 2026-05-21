from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import json
import os
from sqlalchemy.orm import Session
from utils.llm import generate_question, evaluate_answer
from utils.db import get_db, get_or_create_session

app = FastAPI(title="EcoQuest API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class QuestionRequest(BaseModel):
    content: str

class EvaluationRequest(BaseModel):
    question: str
    correct_answer: str
    user_answer: str

class ProgressUpdateRequest(BaseModel):
    is_correct: bool

@app.get("/api/state")
def get_current_state(db: Session = Depends(get_db)):
    session = get_or_create_session(db)
    return {
        "current_module_index": session.current_module_index,
        "current_submodule_index": session.current_submodule_index,
        "score": session.score
    }

@app.post("/api/state/reset")
def reset_state(db: Session = Depends(get_db)):
    session = get_or_create_session(db)
    session.current_module_index = 0
    session.current_submodule_index = 0
    session.score = 0
    db.commit()
    return {"message": "Progress reset successfully"}

@app.get("/api/course")
def get_course_data():
    path = os.path.join("knowledge_base", "solar_knowledge_base.json")
    try:
        with open(path, "r") as f:
            return json.load(f)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/generate-question")
def api_generate_question(req: QuestionRequest):
    return generate_question(req.content)

@app.post("/api/evaluate-answer")
def api_evaluate_answer(req: EvaluationRequest, db: Session = Depends(get_db)):
    result = evaluate_answer(req.question, req.correct_answer, req.user_answer)
    if result.get("is_correct"):
        session = get_or_create_session(db)
        session.score += 10
        db.commit()
    return result

@app.post("/api/state/advance")
def advance_lesson(req: ProgressUpdateRequest, db: Session = Depends(get_db)):
    session = get_or_create_session(db)
    with open(os.path.join("knowledge_base", "solar_knowledge_base.json"), "r") as f:
        course = json.load(f)
    modules = course.get("modules", [])
    current_module = modules[session.current_module_index]
    submodules = current_module.get("submodules", [])
    if session.current_submodule_index < len(submodules) - 1:
        session.current_submodule_index += 1
    elif session.current_module_index < len(modules) - 1:
        session.current_module_index += 1
        session.current_submodule_index = 0
    else:
        return {"status": "completed", "message": "Course fully completed!"}
    db.commit()
    return {
        "status": "advanced",
        "current_module_index": session.current_module_index,
        "current_submodule_index": session.current_submodule_index
    }
