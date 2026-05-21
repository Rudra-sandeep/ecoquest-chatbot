import os
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/ecoquest.db")

# Ensure the data directory exists
os.makedirs(os.path.dirname(DATABASE_URL.replace("sqlite:///", "")), exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class UserSession(Base):
    __tablename__ = "user_sessions"

    session_id = Column(String, primary_key=True, index=True, default="default_user")
    current_module_index = Column(Integer, default=0)
    current_submodule_index = Column(Integer, default=0)
    score = Column(Integer, default=0)

# Create the database table if it doesn't exist
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_or_create_session(db, session_id: str = "default_user") -> UserSession:
    """Fetches the session from the DB or creates a fresh one if missing."""
    session = db.query(UserSession).filter(UserSession.session_id == session_id).first()
    if not session:
        session = UserSession(session_id=session_id)
        db.add(session)
        db.commit()
        db.refresh(session)
    return session
