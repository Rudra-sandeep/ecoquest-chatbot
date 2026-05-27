from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import create_engine, Column, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import declarative_base, sessionmaker
from utils.config import get_database_url, DATA_DIR

DATABASE_URL = get_database_url()
DATA_DIR.mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class TopicProgressV2(Base):
    __tablename__ = "topic_progress_v2"
    __table_args__ = (UniqueConstraint("user_id", "topic", name="uq_user_topic"),)

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String, nullable=False, index=True)
    topic = Column(String, nullable=False, index=True)

    current_module_index = Column(Integer, default=0)
    current_lesson_index = Column(Integer, default=0)
    learning_state = Column(String, default="not_started")
    is_in_revision_mode = Column(Integer, default=0)

    # JSON arrays encoded as text for SQLite portability.
    failed_lessons = Column(Text, default="[]")
    revision_queue = Column(Text, default="[]")

    # Mastery signals
    attempt_count = Column(Integer, default=0)
    first_try_correct = Column(Integer, default=0)
    revision_cleared = Column(Integer, default=1)

    # Active question cache
    last_question = Column(Text, default="")
    last_correct_answer = Column(Text, default="")
    last_question_type = Column(String, default="")
    last_options = Column(Text, default="[]")

    # A coarse "current question attempt index" to derive first-try correctness.
    current_question_attempts = Column(Integer, default=0)

    created_at = Column(String, default=lambda: datetime.now(timezone.utc).isoformat())
    updated_at = Column(String, default=lambda: datetime.now(timezone.utc).isoformat())


class ConversationMessage(Base):
    __tablename__ = "conversation_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String, nullable=False, index=True)
    session_id = Column(String, nullable=False, index=True)
    topic = Column(String, nullable=True, index=True)
    role = Column(String, nullable=False)  # user | assistant | system
    content = Column(Text, nullable=False)
    created_at = Column(String, default=lambda: datetime.now(timezone.utc).isoformat())


Base.metadata.create_all(bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def touch_progress(progress: TopicProgressV2):
    progress.updated_at = datetime.now(timezone.utc).isoformat()


def get_or_create_progress(db, user_id: str, topic: str) -> TopicProgressV2:
    progress = (
        db.query(TopicProgressV2)
        .filter(TopicProgressV2.user_id == user_id, TopicProgressV2.topic == topic)
        .first()
    )
    if not progress:
        progress = TopicProgressV2(user_id=user_id, topic=topic)
        db.add(progress)
        db.commit()
        db.refresh(progress)
    return progress


def save_message(db, *, user_id: str, session_id: str, topic: str | None, role: str, content: str):
    record = ConversationMessage(
        user_id=user_id,
        session_id=session_id,
        topic=topic,
        role=role,
        content=content,
    )
    db.add(record)
