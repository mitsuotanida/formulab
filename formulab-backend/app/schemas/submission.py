import uuid
from datetime import datetime
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class SubmissionCreate(BaseModel):
    exercise_id: uuid.UUID
    content: str = Field(min_length=1, max_length=12000)
    time_spent_sec: Optional[int] = Field(default=None, ge=0, le=86400)
    hints_used: int = Field(default=0, ge=0, le=10)


class FeedbackComponent(BaseModel):
    score: int
    max: int
    comment: str


class FeedbackError(BaseModel):
    code: str
    severity: str = "media"
    where: str = ""
    what: str = ""
    why: str = ""
    how_to_fix: str = ""


class SubmissionFeedback(BaseModel):
    overall: str
    variables: FeedbackComponent
    objective: FeedbackComponent
    constraints: FeedbackComponent
    classification: FeedbackComponent
    hints: List[str] = []
    strengths: List[str] = []
    errors: List[FeedbackError] = []
    priority_fixes: List[str] = []
    next_step: str = ""
    classification_ok: Optional[bool] = None


class BadgeEarned(BaseModel):
    id: int
    name: str
    icon: str


class SubmissionOut(BaseModel):
    id: uuid.UUID
    exercise_id: uuid.UUID
    score: Optional[int]
    xp_earned: int
    hints_used: int
    attempt_number: int = 1
    evaluation_status: str
    feedback: Optional[SubmissionFeedback] = None
    xp_breakdown: Optional[Dict[str, int]] = None
    badges_earned: List[BadgeEarned] = []
    level_up: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SubmissionPending(BaseModel):
    submission_id: uuid.UUID
    status: str
    poll_url: str
    attempt_number: int = 1
    quota: Optional[Dict[str, Any]] = None


class QuotaOut(BaseModel):
    limit: Optional[int]
    used: int
    remaining: Optional[int]
    unlimited: bool
    resets_at: str
    timezone: str
