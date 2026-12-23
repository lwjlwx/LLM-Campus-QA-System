"""系统元信息接口：健康检查与模型列表。"""
from fastapi import APIRouter

from .. import config, db, llm, rag

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health")
def health():
    models = llm.list_models()
    store = rag.get_store()
    cloud = config.LLM_PROVIDER in {"openai_compatible", "deepseek", "openai"}
    ready = bool(config.LLM_API_KEY) if cloud else (config.LLM_MODEL in models or f"{config.LLM_MODEL}:latest" in models)
    return {
        "ok": True,
        "provider": config.LLM_PROVIDER,
        "ollama_host": config.OLLAMA_HOST,
        "llm_model": llm.current_model(),
        "embed_model": config.EMBED_MODEL,
        "llm_ready": ready,
        "llm_status": ("configured" if ready else "unconfigured") if cloud else ("installed" if ready else "unavailable"),
        "embed_ready": config.EMBED_MODEL in models or f"{config.EMBED_MODEL}:latest" in models,
        "installed_models": models,
        "kb_chunks": len(store.chunks),
        "kb_documents": db.list_documents(),
    }


@router.get("/models")
def models():
    return {"models": llm.list_models()}
