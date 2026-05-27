from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.schemas import ChatMessageRequest, ProgressResetRequest
from app.chat_service import (
    chat_message_service,
    get_progress_service,
    list_topics_service,
    reset_progress_service,
)
from utils.db import get_db

router = APIRouter(prefix="/api")


@router.get("/v1/topics")
def list_topics():
    return list_topics_service()


@router.get("/v1/progress/{topic}")
def get_progress(topic: str, user_id: str = "beta_user", db: Session = Depends(get_db)):
    return get_progress_service(db=db, topic=topic, user_id=user_id)


@router.post("/v1/progress/reset")
def reset_progress(req: ProgressResetRequest, db: Session = Depends(get_db)):
    return reset_progress_service(db=db, req=req)


@router.post("/v1/chat/message")
def chat_message(req: ChatMessageRequest, db: Session = Depends(get_db)):
    return chat_message_service(db=db, req=req)


@router.post("/chat/message")
def chat_message_legacy(req: ChatMessageRequest, db: Session = Depends(get_db)):
    return chat_message_service(db=db, req=req)
