"""对话记录接口：历史会话的查询与删除。"""
from fastapi import APIRouter, HTTPException

from .. import db

router = APIRouter(prefix="/api/conversations", tags=["history"])


@router.get("")
def list_conversations():
    return db.list_conversations()


@router.get("/{cid}/messages")
def get_messages(cid: str):
    if not db.conversation_exists(cid):
        raise HTTPException(status_code=404, detail="会话不存在")
    return db.get_messages(cid)


@router.delete("/{cid}")
def delete_conversation(cid: str):
    if not db.conversation_exists(cid):
        raise HTTPException(status_code=404, detail="会话不存在")
    db.delete_conversation(cid)
    return {"deleted": cid}
