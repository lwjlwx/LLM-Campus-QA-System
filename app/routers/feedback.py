"""回答质量反馈接口。"""
from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from .. import db

router = APIRouter(prefix="/api", tags=["feedback"])


class FeedbackRequest(BaseModel):
    value: str = Field(..., pattern="^(helpful|needs_work)$")


@router.post("/messages/{message_id}/feedback")
def feedback(message_id: int, req: FeedbackRequest):
    try:
        db.add_feedback(message_id, req.value)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"message_id": message_id, "value": req.value}


@router.get("/feedback/summary")
def feedback_summary():
    return db.get_feedback_summary()
