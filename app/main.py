"""应用入口：创建 FastAPI 应用、挂载静态资源、注册路由。"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, db
from .routers import chat, feedback, history, knowledge, meta, settings

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    """应用启动时初始化目录与数据库。"""
    config.ensure_dirs()
    db.init_db()
    yield


app = FastAPI(
    title="校园课程智能问答系统",
    description="基于 LLM + RAG 的校园课程智能问答系统，提供课程答疑、知识库问答、多轮对话与问答记录管理。",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router)
app.include_router(history.router)
app.include_router(knowledge.router)
app.include_router(meta.router)
app.include_router(feedback.router)
app.include_router(settings.router)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(str(STATIC_DIR / "index.html"))
