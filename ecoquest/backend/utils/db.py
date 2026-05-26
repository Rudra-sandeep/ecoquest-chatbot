import os
from sqlalchemy import create_engine, Column, Integer, String
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///../data/ecoquest.db")

# Ensure the data directory folder exists
os.makedirs(os.path.dirname(DATABASE_URL.replace("sqlite:///", "")), exist_ok=True)

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class TopicProgress(Base):
    """
    Tracks the active progress state of the application.
    Each row represents an energy source (e.g., 'solar', 'wind').
    """
    __tablename__ = "topic_progress"

    # The topic name serves as our unique row identifier
    energy_topic = Column(String, primary_key=True)  # "solar", "wind", "hydro"
    
    # Where they are right now inside this specific topic
    current_module_index = Column(Integer, default=0)
    current_lesson_index = Column(Integer, default=0)
    
    # 0 = Normal Teaching, 1 = Revision Phase loop
    is_in_revision_mode = Column(Integer, default=0)  
    
    # Stores failed items as a clean string: "2,5,7"
    failed_lessons = Column(String, default="")  

# Create the database table instantly if missing
Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_or_create_topic_state(db, topic: str) -> TopicProgress:
    """
    Fetches the saved progress for a selected energy topic.
    If the topic hasn't been studied yet, it boots it up at step zero.
    """
    state = db.query(TopicProgress).filter(TopicProgress.energy_topic == topic).first()
    if not state:
        state = TopicProgress(energy_topic=topic)
        db.add(state)
        db.commit()
        db.refresh(state)
    return state