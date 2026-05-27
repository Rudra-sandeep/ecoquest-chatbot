from typing import Optional
from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    user_id: str = Field(default="beta_user")
    session_id: Optional[str] = None
    topic: Optional[str] = None
    mode: str = Field(default="guided")  # guided | chat
    message: str


class ProgressResetRequest(BaseModel):
    user_id: str = Field(default="beta_user")
    topic: str
    mode: str = "track_reset"  # module_reset | track_reset
