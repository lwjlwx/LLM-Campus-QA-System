"""本地运行时模型设置接口。"""
import os
import tempfile
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from .. import config, llm

router = APIRouter(prefix="/api/settings", tags=["settings"])


class LLMSettingsUpdate(BaseModel):
    provider: Literal["openai_compatible", "ollama"]
    base_url: str = Field(default="", max_length=500)
    api_model: str = Field(default="", max_length=120)
    api_key: str = Field(default="", max_length=4096)
    clear_api_key: bool = False
    http_proxy: str = Field(default="", max_length=500)
    clear_proxy: bool = False
    ollama_model: str = Field(default="", max_length=120)
    ollama_host: str = Field(default="", max_length=500)


def _require_same_origin(request: Request) -> None:
    """阻止其他网站借用户浏览器修改本机保存的模型配置。"""
    origin = request.headers.get("origin")
    if origin and urlsplit(origin).netloc.lower() != request.headers.get("host", "").lower():
        raise HTTPException(status_code=403, detail="模型设置只允许从本项目页面修改")


def _validate_http_url(value: str, field_name: str, allow_credentials: bool = False) -> str:
    value = value.strip().rstrip("/")
    try:
        parsed = urlsplit(value)
        valid_port = parsed.port is None or 1 <= parsed.port <= 65535
    except ValueError:
        parsed = urlsplit("")
        valid_port = False
    if (parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or not valid_port
            or (not allow_credentials and (parsed.username or parsed.password))
            or (not allow_credentials and (parsed.query or parsed.fragment))
            or any(ch.isspace() for ch in value)):
        raise HTTPException(status_code=422, detail=f"{field_name} 必须是有效的 HTTP(S) 地址")
    return value


def _persist_env(values: dict[str, str]) -> None:
    """原子更新项目 .env 中指定的键，保留其他配置和注释。"""
    env_path = config.BASE_DIR / ".env"
    lines = env_path.read_text(encoding="utf-8-sig").splitlines() if env_path.exists() else []
    remaining = dict(values)
    output: list[str] = []
    written: set[str] = set()
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in line:
            key = line.partition("=")[0].strip()
            if key in values:
                if key not in written:
                    output.append(f"{key}={values[key]}")
                    written.add(key)
                    remaining.pop(key, None)
                continue
        output.append(line)
    output.extend(f"{key}={value}" for key, value in remaining.items())
    content = "\n".join(output).rstrip() + "\n"

    temp_name = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=config.BASE_DIR,
            prefix=".env.", suffix=".tmp", delete=False,
        ) as temp_file:
            temp_name = temp_file.name
            temp_file.write(content)
        os.replace(temp_name, env_path)
    except OSError as exc:
        if temp_name and os.path.exists(temp_name):
            os.unlink(temp_name)
        raise HTTPException(status_code=500, detail="无法保存本地模型配置，请检查项目目录权限") from exc


@router.get("/llm")
def get_llm_settings():
    """返回非敏感配置；绝不把 API Key 或代理凭证发回浏览器。"""
    return {
        "provider": "ollama" if config.LLM_PROVIDER == "ollama" else "openai_compatible",
        "base_url": config.LLM_BASE_URL,
        "api_model": config.LLM_API_MODEL,
        "api_key_configured": bool(config.LLM_API_KEY),
        "proxy_configured": bool(config.LLM_HTTP_PROXY),
        "ollama_model": config.LLM_MODEL,
        "ollama_host": config.OLLAMA_HOST,
    }


@router.post("/llm/test")
def test_llm_connection(request: Request):
    """用一个极短请求验证当前已保存的模型配置和网络连接。"""
    _require_same_origin(request)
    try:
        llm.chat(
            [
                {"role": "system", "content": "你正在进行连通性测试。只回复 OK。"},
                {"role": "user", "content": "请回复 OK。"},
            ],
            temperature=0,
        )
    except llm.LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"ok": True, "provider": config.LLM_PROVIDER, "model": llm.current_model()}


@router.put("/llm")
def update_llm_settings(payload: LLMSettingsUpdate, request: Request):
    """保存设置到 .env 并立即更新当前进程，新请求无需重启即可生效。"""
    _require_same_origin(request)

    provider = payload.provider
    base_url = config.LLM_BASE_URL
    if payload.base_url.strip():
        base_url = _validate_http_url(payload.base_url, "API 地址")
    if provider == "openai_compatible" and not payload.api_model.strip():
        raise HTTPException(status_code=422, detail="请填写云端 API 模型名称")
    if any("\n" in value or "\r" in value for value in (payload.api_model, payload.ollama_model)):
        raise HTTPException(status_code=422, detail="模型名称不能包含换行")

    ollama_host = config.OLLAMA_HOST
    if payload.ollama_host.strip():
        ollama_host = _validate_http_url(payload.ollama_host, "Ollama 地址")
    ollama_model = payload.ollama_model.strip() or config.LLM_MODEL

    if payload.clear_api_key:
        api_key = ""
    elif payload.api_key:
        api_key = payload.api_key.strip()
        if "\n" in api_key or "\r" in api_key:
            raise HTTPException(status_code=422, detail="API Key 不能包含换行")
    else:
        api_key = config.LLM_API_KEY

    if payload.clear_proxy:
        proxy = ""
    elif payload.http_proxy.strip():
        proxy = _validate_http_url(payload.http_proxy, "代理地址", allow_credentials=True)
    else:
        proxy = config.LLM_HTTP_PROXY

    env_values = {
        "LLM_PROVIDER": provider,
        "LLM_API_KEY": api_key,
        "LLM_BASE_URL": base_url,
        "LLM_API_MODEL": payload.api_model.strip() or config.LLM_API_MODEL,
        "LLM_HTTP_PROXY": proxy,
        "LLM_MODEL": ollama_model,
        "OLLAMA_HOST": ollama_host,
        # 清空旧别名，避免本地 .env 冗余保存两份密钥；通用键名优先且为唯一存储项。
        "DEEPSEEK_API_KEY": "",
        "DEEPSEEK_BASE_URL": "",
        "DEEPSEEK_MODEL": "",
        "DEEPSEEK_HTTP_PROXY": "",
    }
    _persist_env(env_values)

    config.LLM_PROVIDER = provider
    config.LLM_API_KEY = api_key
    config.LLM_BASE_URL = base_url
    config.LLM_API_MODEL = env_values["LLM_API_MODEL"]
    config.LLM_HTTP_PROXY = proxy
    config.LLM_MODEL = ollama_model
    config.OLLAMA_HOST = ollama_host
    config.DEEPSEEK_API_KEY = api_key
    config.DEEPSEEK_BASE_URL = base_url
    config.DEEPSEEK_MODEL = config.LLM_API_MODEL
    config.DEEPSEEK_HTTP_PROXY = proxy
    for key, value in env_values.items():
        os.environ[key] = value

    return {
        "ok": True,
        "provider": provider,
        "llm_model": llm.current_model(),
        "llm_ready": llm.is_llm_ready(),
        "api_key_configured": bool(config.LLM_API_KEY),
        "proxy_configured": bool(config.LLM_HTTP_PROXY),
        "ollama_host": config.OLLAMA_HOST,
    }
