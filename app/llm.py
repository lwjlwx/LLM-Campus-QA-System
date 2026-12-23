"""LLM 调用封装：对话（OpenAI 兼容云端 API 或本地 Ollama）与文本向量化。

- 对话生成：支持 OpenAI 兼容的 /chat/completions API，也可切回本地 Ollama。
- 文本向量化：始终使用本地 Ollama 的 /api/embed（nomic-embed-text）。
- /api/tags     查询 Ollama 已安装模型（用于健康检查）。
"""
import json
from typing import List, Dict, Any, Iterator

import requests

from . import config


class LLMError(Exception):
    """LLM 调用过程中的异常。"""


def _cloud_api_session() -> requests.Session:
    """创建云端 API 会话。

    默认不读取系统代理，避免 Windows 中残留的 127.0.0.1:9 等失效代理
    影响请求；需要代理时由项目根目录 .env 中的 LLM_HTTP_PROXY 显式指定。
    """
    session = requests.Session()
    session.trust_env = False
    if config.LLM_HTTP_PROXY:
        session.proxies.update({
            "http": config.LLM_HTTP_PROXY,
            "https": config.LLM_HTTP_PROXY,
        })
    return session


def _post(path: str, payload: Dict[str, Any], timeout: int = 300) -> Dict[str, Any]:
    url = config.OLLAMA_HOST + path
    try:
        resp = requests.post(url, json=payload, timeout=(10, timeout))
    except requests.RequestException as exc:
        raise LLMError(
            "无法连接 Ollama 服务，请确认 Ollama 已启动并检查服务地址"
        ) from exc
    try:
        _check_status(resp, "Ollama")
        data = _json_body(resp)
        if data.get("error"):
            raise LLMError("Ollama 请求失败，请检查模型是否安装")
        return data
    finally:
        resp.close()


def _check_status(resp, service="云端模型 API"):
    if resp.status_code == 200:
        return
    reasons = {401: "密钥无效或已过期", 403: "无访问权限", 402: "账户余额不足",
               404: "接口地址或模型名称有误", 429: "请求过于频繁或额度不足"}
    reason = reasons.get(resp.status_code, "服务暂不可用，请稍后重试")
    # 不把上游原文或带代理凭据的异常信息回显到浏览器。
    raise LLMError(f"{service} 返回 {resp.status_code}：{reason}")


def _json_body(resp):
    try:
        data = resp.json()
    except ValueError as exc:
        raise LLMError("模型服务返回了无法解析的内容") from exc
    if not isinstance(data, dict):
        raise LLMError("模型服务返回格式异常")
    return data


def _answer_content(content):
    if not isinstance(content, str) or not content.strip():
        raise LLMError("模型未返回有效文本，请检查模型设置后重试")
    return content


def _finish_reason(reason):
    if reason == "length":
        raise LLMError("回答达到长度上限，请缩小问题范围或提高 MAX_TOKENS")
    if reason not in (None, "stop"):
        raise LLMError("模型未完成文本回答，请重试")


def _is_cloud_api() -> bool:
    """是否使用兼容 OpenAI 格式的云端 API。"""
    return config.LLM_PROVIDER in {"deepseek", "openai_compatible", "openai"}


def current_model() -> str:
    """当前实际使用的对话大模型名称（用于健康检查展示）。"""
    return config.LLM_API_MODEL if _is_cloud_api() else config.LLM_MODEL


def is_llm_ready() -> bool:
    """判断云端 API Key 是否配置，或本地 Ollama 模型是否安装。"""
    if _is_cloud_api():
        return bool(config.LLM_API_KEY)
    return check_model(config.LLM_MODEL)


def _cloud_api_headers() -> Dict[str, str]:
    return {
        "Authorization": f"Bearer {config.LLM_API_KEY}",
        "Content-Type": "application/json",
    }


def _cloud_chat_url() -> str:
    """拼接兼容 API 地址，避免用户误写或重复拼接接口路径。"""
    base = config.LLM_BASE_URL.rstrip("/")
    suffix = "/chat/completions"
    return base if base.endswith(suffix) else base + suffix


def _cloud_api_chat(messages: List[Dict[str, str]], model: str,
                    temperature: float) -> str:
    """非流式调用 OpenAI 兼容 /chat/completions 接口。"""
    if not config.LLM_API_KEY:
        raise LLMError("未配置 LLM_API_KEY，请在项目根目录的 .env 文件中填入云端 API Key")
    payload = {
        "model": model or config.LLM_API_MODEL,
        "messages": messages,
        "stream": False,
        "temperature": temperature,
        "max_tokens": config.MAX_TOKENS,
    }
    url = _cloud_chat_url()
    session = _cloud_api_session()
    resp = None
    try:
        resp = session.post(url, json=payload, headers=_cloud_api_headers(), timeout=(10, 120))
        _check_status(resp)
        data = _json_body(resp)
        choice = data["choices"][0]
        if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
            raise LLMError("云端模型 API 返回格式异常")
        _finish_reason(choice.get("finish_reason"))
        return _answer_content(choice["message"]["content"])
    except requests.RequestException as exc:
        raise LLMError("无法连接云端模型 API，请检查网络、服务地址及代理配置") from exc
    except (KeyError, IndexError, TypeError) as exc:
        raise LLMError("云端模型 API 返回格式异常") from exc
    finally:
        if resp is not None:
            resp.close()
        session.close()


def _cloud_api_chat_stream(messages: List[Dict[str, str]], model: str,
                           temperature: float) -> Iterator[str]:
    """流式调用 OpenAI 兼容接口，逐个产出文本增量。"""
    if not config.LLM_API_KEY:
        raise LLMError("未配置 LLM_API_KEY，请在项目根目录的 .env 文件中填入云端 API Key")
    payload = {
        "model": model or config.LLM_API_MODEL,
        "messages": messages,
        "stream": True,
        "temperature": temperature,
        "max_tokens": config.MAX_TOKENS,
    }
    url = _cloud_chat_url()
    session = _cloud_api_session()
    resp = None
    try:
        resp = session.post(url, json=payload, headers=_cloud_api_headers(),
                            stream=True, timeout=(10, 120))
        _check_status(resp)
    except requests.RequestException as exc:
        session.close()
        raise LLMError("无法连接云端模型 API，请检查网络、服务地址及代理配置") from exc
    except LLMError:
        if resp is not None:
            resp.close()
        session.close()
        raise

    def _gen() -> Iterator[str]:
        try:
            resp.encoding = "utf-8"
            finished = False
            for line in resp.iter_lines(chunk_size=1, decode_unicode=True):
                if not line:
                    continue
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if data_str == "[DONE]":
                    finished = True
                    break
                try:
                    data = json.loads(data_str)
                except json.JSONDecodeError as exc:
                    raise LLMError("模型返回了无法解析的流式内容") from exc
                if not isinstance(data, dict):
                    raise LLMError("模型返回格式异常")
                if data.get("error"):
                    raise LLMError("模型服务报告生成失败，请检查模型设置或稍后重试")
                choices = data.get("choices") or []
                if not choices:
                    continue
                if not isinstance(choices, list) or not isinstance(choices[0], dict):
                    raise LLMError("模型返回格式异常")
                reason = choices[0].get("finish_reason")
                _finish_reason(reason)
                if reason == "stop":
                    finished = True
                delta = choices[0].get("delta") or {}
                if not isinstance(delta, dict):
                    raise LLMError("模型返回格式异常")
                token = delta.get("content") or ""
                if not isinstance(token, str):
                    raise LLMError("模型返回了非文本内容")
                if token:
                    yield token
            if not finished:
                raise LLMError("模型连接提前关闭，回答未完成")
        except requests.RequestException as exc:
            raise LLMError("模型连接中断或超时，请重试") from exc
        finally:
            resp.close()
            session.close()
    return _gen()


def chat(messages: List[Dict[str, str]], model: str = None,
         temperature: float = None) -> str:
    """调用大模型生成回答（云端兼容 API 或本地 Ollama）。

    messages: [{"role": "system"|"user"|"assistant", "content": "..."}, ...]
    """
    temperature = config.TEMPERATURE if temperature is None else temperature
    if _is_cloud_api():
        return _cloud_api_chat(messages, model, temperature)

    model = model or config.LLM_MODEL
    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_ctx": config.NUM_CTX,
            "num_predict": config.MAX_TOKENS,
        },
        "keep_alive": config.KEEP_ALIVE,
    }
    data = _post("/api/chat", payload)
    _finish_reason(data.get("done_reason"))
    message = data.get("message") or {}
    if not isinstance(message, dict):
        raise LLMError("Ollama 返回格式异常")
    return _answer_content(message.get("content"))


def chat_stream(messages: List[Dict[str, str]], model: str = None,
                temperature: float = None) -> Iterator[str]:
    """流式调用大模型，逐个产出文本片段（token）。

    与 chat() 的唯一区别是 stream=True：边生成边返回，前端可实时显示。
    """
    temperature = config.TEMPERATURE if temperature is None else temperature
    if _is_cloud_api():
        return _cloud_api_chat_stream(messages, model, temperature)

    model = model or config.LLM_MODEL
    payload = {
        "model": model,
        "messages": messages,
        "stream": True,
        "options": {
            "temperature": temperature,
            "num_ctx": config.NUM_CTX,
            "num_predict": config.MAX_TOKENS,
        },
        "keep_alive": config.KEEP_ALIVE,
    }
    url = config.OLLAMA_HOST + "/api/chat"
    try:
        resp = requests.post(url, json=payload, stream=True, timeout=(10, 120))
    except requests.RequestException as exc:
        raise LLMError(
            "无法连接 Ollama 服务，请确认 Ollama 已启动并检查服务地址"
        ) from exc
    try:
        _check_status(resp, "Ollama")
    except LLMError:
        resp.close()
        raise

    def _gen() -> Iterator[str]:
        try:
            resp.encoding = "utf-8"
            finished = False
            for line in resp.iter_lines(chunk_size=1, decode_unicode=True):
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise LLMError("Ollama 返回了无法解析的内容") from exc
                if not isinstance(data, dict):
                    raise LLMError("Ollama 返回格式异常")
                if data.get("error"):
                    raise LLMError("Ollama 生成失败，请检查模型运行状态")
                message = data.get("message") or {}
                if not isinstance(message, dict):
                    raise LLMError("Ollama 返回格式异常")
                token = message.get("content") or ""
                if not isinstance(token, str):
                    raise LLMError("Ollama 返回了非文本内容")
                if token:
                    yield token
                if data.get("done"):
                    if data.get("done_reason") == "length":
                        raise LLMError("回答达到长度上限，请缩小问题范围或提高 MAX_TOKENS")
                    finished = True
                    break
            if not finished:
                raise LLMError("Ollama 连接提前关闭，回答未完成")
        except requests.RequestException as exc:
            raise LLMError("Ollama 连接中断或超时，请重试") from exc
        finally:
            resp.close()
    return _gen()


def embed(texts: List[str], model: str = None) -> List[List[float]]:
    """将文本列表向量化，返回与 texts 等长的向量列表。"""
    model = model or config.EMBED_MODEL
    data = _post("/api/embed", {"model": model, "input": texts,
                                "keep_alive": config.KEEP_ALIVE})
    vectors = data.get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise LLMError("向量模型返回结果数量异常")
    return vectors


def list_models() -> List[str]:
    """返回 Ollama 中已安装的模型名列表。"""
    try:
        with requests.get(config.OLLAMA_HOST + "/api/tags", timeout=(2, 3)) as resp:
            if resp.status_code != 200:
                return []
            return [m.get("name", "") for m in resp.json().get("models", [])]
    except (requests.RequestException, ValueError, TypeError, AttributeError):
        return []


def check_model(model: str) -> bool:
    """判断某个模型是否已安装（兼容 `name` 与 `name:latest` 两种写法）。"""
    models = list_models()
    return model in models or f"{model}:latest" in models
