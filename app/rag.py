"""RAG 知识库模块：文档加载、文本切片、向量化、向量检索。

设计说明（可写入报告）：
- 采用「嵌入模型 + 余弦相似度」实现轻量级向量检索，不依赖重量级向量数据库，
  离线可用、零成本，适合校园课程资料的规模；
- 文本按字符窗口切片并保留重叠，尽量在句子/段落边界断开，保证语义完整；
- 向量和元数据以单个 .npz 快照原子写入，兼容读取旧版两个文件。
"""
from __future__ import annotations

import json
import os
import re
import threading
import uuid
from pathlib import Path
from typing import List, Dict, Tuple

import numpy as np

from . import config, llm

SUPPORTED_EXT = {".txt", ".md", ".markdown", ".pdf"}


# ---------------------------------------------------------------------------
# 文档加载
# ---------------------------------------------------------------------------
def extract_text(path: Path) -> str:
    """按扩展名抽取文本内容。"""
    ext = path.suffix.lower()
    if ext in (".txt", ".md", ".markdown"):
        return path.read_text(encoding="utf-8", errors="strict")
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise llm.LLMError("解析 PDF 需要安装 pypdf，请执行 pip install pypdf") from exc
        reader = PdfReader(str(path))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)
    raise ValueError(f"不支持的文件类型：{ext}")


# ---------------------------------------------------------------------------
# 文本切片
# ---------------------------------------------------------------------------
def split_text(text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
    """将长文本切成带重叠的片段。"""
    chunk_size = config.CHUNK_SIZE if chunk_size is None else chunk_size
    overlap = config.CHUNK_OVERLAP if overlap is None else overlap
    if chunk_size < 2 or not 0 <= overlap < chunk_size // 2:
        raise ValueError("切片长度必须至少为 2，重叠长度须小于切片长度的一半")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []

    chunks: List[str] = []
    n = len(text)
    start = 0
    while start < n:
        end = min(start + chunk_size, n)
        if end < n:
            # 尽量在句子/段落边界断开，避免截断语义
            window = text[start:end]
            for sep in ("\n", "。", "！", "？", "；", ".", "!", "?", ";"):
                idx = window.rfind(sep)
                if idx > chunk_size * 0.5:
                    end = start + idx + 1
                    break
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= n:
            break
        start = end - overlap
    return chunks


# ---------------------------------------------------------------------------
# 向量库
# ---------------------------------------------------------------------------
class VectorStore:
    """基于余弦相似度的轻量向量库。"""

    def __init__(self, data_dir: Path):
        data_dir.mkdir(parents=True, exist_ok=True)
        self.snapshot_file = data_dir / "store.npz"
        self._lock = threading.RLock()
        self.chunks_file = data_dir / "chunks.json"
        self.vectors_file = data_dir / "vectors.npz"
        self.chunks: List[Dict] = []          # 每个元素：{id, doc_id, doc_name, text}
        self.vectors: np.ndarray | None = None  # (N, dim) 已归一化
        self._load()

    # ---- 持久化 ----
    def _load(self) -> None:
        try:
            if self.snapshot_file.exists():
                with np.load(self.snapshot_file, allow_pickle=False) as data:
                    self.chunks = json.loads(str(data["chunks"].item()))
                    self.vectors = data["vectors"].astype(np.float32)
                    if str(data["model"].item()).removesuffix(":latest") != config.EMBED_MODEL.removesuffix(":latest"):
                        raise ValueError("向量模型已改变")
            elif self.chunks_file.exists() and self.vectors_file.exists():
                self.chunks = json.loads(self.chunks_file.read_text(encoding="utf-8"))
                with np.load(self.vectors_file, allow_pickle=False) as data:
                    self.vectors = data["vectors"].astype(np.float32)
            elif self.chunks_file.exists() or self.vectors_file.exists():
                raise ValueError("知识库文件不完整")
            if self.vectors is not None:
                if self.vectors.ndim != 2 or len(self.vectors) != len(self.chunks) or not np.isfinite(self.vectors).all():
                    raise ValueError("知识库向量与资料不一致")
        except (OSError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            raise llm.LLMError("知识库文件不完整、已损坏或向量模型发生变化，请备份后重新导入资料") from exc

    def _save(self, chunks, vectors) -> None:
        """先写完整快照，再替换目标；旧格式文件保留用于备份。"""
        temp = self.snapshot_file.with_name(f"store-{uuid.uuid4().hex}.tmp")
        try:
            with temp.open("wb") as file:
                np.savez_compressed(file, vectors=vectors,
                                    chunks=np.asarray(json.dumps(chunks, ensure_ascii=False)),
                                    model=np.asarray(config.EMBED_MODEL))
                file.flush()
                os.fsync(file.fileno())
            os.replace(temp, self.snapshot_file)
        finally:
            temp.unlink(missing_ok=True)

    # ---- 写入 ----
    def add_document(self, doc_id: str, doc_name: str, chunks: List[str]) -> int:
        """将文档切片向量化并加入向量库，返回成功写入的切片数。"""
        if not chunks:
            return 0
        vectors = llm.embed(chunks)
        if len(vectors) != len(chunks):
            raise llm.LLMError("向量化结果数量与切片数量不一致")
        matrix = self._embedding_matrix(vectors, len(chunks))
        added = [{
                "id": uuid.uuid4().hex,
                "doc_id": doc_id,
                "doc_name": doc_name,
                "text": text,
            } for text in chunks]
        with self._lock:
            if self.vectors is not None and self.vectors.shape[1] != matrix.shape[1]:
                raise llm.LLMError("向量维度与现有知识库不同，请使用原向量模型或重新导入知识库")
            combined = np.vstack([self.vectors, matrix]) if self.vectors is not None else matrix
            metadata = self.chunks + added
            self._save(metadata, combined)
            self.chunks, self.vectors = metadata, combined
        return len(chunks)

    # ---- 检索 ----
    def search(self, query: str, top_k: int = None) -> List[Dict]:
        """返回最相关片段：[{text, doc_name, score, lexical_match}]。

        embedding 模型对中文短句的分数区分度有限，因此增加轻量的关键词覆盖检查，
        避免把完全无关的课程片段注入提示词。关键词检查只作为门槛，最终排序仍使用
        余弦相似度。
        """
        top_k = config.TOP_K if top_k is None else top_k
        if top_k < 1:
            return []
        with self._lock:
            chunks, vectors = self.chunks, self.vectors
            if vectors is None or not chunks:
                return []
            query_terms = self._query_terms(query, chunks)
        if not query_terms:
            return []
        # 先检查主题匹配，再请求向量服务。无关问题不依赖 Ollama 的连接状态。
        core_terms = [term for term in query_terms if len(term) >= 3 or re.match(r"[A-Za-z]", term)]
        candidates = {i for i, c in enumerate(chunks)
                      if self._lexical_match(query_terms, c["text"]) >= min(2, len(query_terms))
                      and all(term.lower() in c["text"].lower() for term in core_terms)}
        if not candidates:
            return []
        qv = self._embedding_matrix(llm.embed([query]), 1)[0]
        if vectors.shape[1] != len(qv):
            raise llm.LLMError("查询向量与知识库维度不一致，请检查向量模型")
        scores = vectors @ qv
        order = np.argsort(-scores)
        results = []
        for i in order:
            if len(results) >= top_k:
                break
            if i not in candidates or scores[i] < config.MIN_SCORE:
                continue
            c = chunks[i]
            lexical_match = self._lexical_match(query_terms, c["text"])
            results.append({
                "id": c["id"],
                "text": c["text"],
                "doc_name": c["doc_name"],
                "score": float(scores[i]),
                "lexical_match": lexical_match,
            })
        return results

    def _query_terms(self, query: str, chunks=None) -> List[str]:
        """从问题中提取当前知识库实际包含的课程术语，去掉自然语言套话。"""
        fillers = (
            "有什么区别", "有什么", "有哪些", "什么是", "是什么", "课程中", "课程", "告诉我", "请问", "介绍",
            "解释", "说明", "总结", "概括", "说说", "帮我", "知识点", "怎么样", "怎么做",
            "为什么", "如何", "哪些", "哪种", "什么", "怎么", "怎样", "方式", "方法",
            "内容", "特点", "原名", "叫什么", "一下", "是否", "可以", "有没有", "属于",
            "进行", "这个", "那个", "今天", "的", "中", "和", "与", "及", "跟", "吗", "呢",
        )
        filler_pattern = re.compile("|".join(map(re.escape, sorted(fillers, key=len, reverse=True))))
        joiner_pattern = re.compile(r"[和与及的中]")
        corpus = "\n".join(chunk["text"].lower() for chunk in (self.chunks if chunks is None else chunks))
        single_char_terms = {"栈", "堆", "树", "图"}
        terms: List[str] = []
        for token in re.findall(r"[A-Za-z][A-Za-z0-9_-]{1,}|[\u4e00-\u9fff]+", query):
            if re.match(r"[A-Za-z]", token):
                normalized = token.lower()
                if normalized not in terms:
                    terms.append(normalized)
                continue
            cleaned = filler_pattern.sub(" ", token)
            cleaned = joiner_pattern.sub(" ", cleaned)
            for phrase in re.findall(r"[\u4e00-\u9fff]+", cleaned):
                pos = 0
                while pos < len(phrase):
                    match = None
                    for end in range(min(len(phrase), pos + 8), pos + 1, -1):
                        candidate = phrase[pos:end]
                        if candidate.lower() in corpus:
                            match = candidate
                            break
                    if match:
                        if match not in terms:
                            terms.append(match)
                        pos += len(match)
                    elif phrase[pos] in single_char_terms and phrase[pos] not in terms:
                        terms.append(phrase[pos])
                        pos += 1
                    else:
                        pos += 1
        return terms

    @staticmethod
    def _lexical_match(terms: List[str], text: str) -> int:
        """统计问题主题词在片段中的覆盖数量。"""
        if not terms:
            return 1
        matched = 0
        for term in terms:
            if term.lower() in text.lower():
                matched += 1
        return matched

    # ---- 删除 ----
    def delete_document(self, doc_id: str) -> int:
        """删除某个文档的所有切片，返回删除数量。"""
        with self._lock:
            keep_idx = [i for i, c in enumerate(self.chunks) if c["doc_id"] != doc_id]
            removed = len(self.chunks) - len(keep_idx)
            if removed == 0:
                return 0
            metadata = [self.chunks[i] for i in keep_idx]
            vectors = self.vectors[keep_idx]
            self._save(metadata, vectors)
            self.chunks, self.vectors = metadata, vectors
            return removed

    @classmethod
    def _embedding_matrix(cls, vectors, count):
        try:
            matrix = np.asarray(vectors, dtype=np.float32)
        except (ValueError, TypeError) as exc:
            raise llm.LLMError("向量模型返回格式异常") from exc
        if (matrix.ndim != 2 or len(matrix) != count or matrix.shape[1] < 1
                or not np.isfinite(matrix).all() or np.any(np.linalg.norm(matrix, axis=1) == 0)):
            raise llm.LLMError("向量模型返回了无效向量")
        return cls._normalize(matrix)

    @staticmethod
    def _normalize(m: np.ndarray) -> np.ndarray:
        norms = np.linalg.norm(m, axis=1, keepdims=True)
        norms[norms == 0] = 1e-9
        return m / norms

    @property
    def doc_names(self) -> List[str]:
        seen: List[str] = []
        for c in self.chunks:
            if c["doc_name"] not in seen:
                seen.append(c["doc_name"])
        return seen


# 全局单例，供路由层使用
_vector_store: VectorStore | None = None
_store_lock = threading.Lock()


def get_store() -> VectorStore:
    global _vector_store
    with _store_lock:
        if _vector_store is None:
            config.ensure_dirs()
            _vector_store = VectorStore(config.KB_DIR)
    return _vector_store


def ingest_file(path: Path, doc_id: str, doc_name: str) -> int:
    """加载文件 -> 切片 -> 向量化入库，返回切片数。"""
    text = extract_text(path)
    chunks = split_text(text)
    if not chunks:
        raise ValueError("文档没有可提取的文字，扫描 PDF 请先进行文字识别")
    return get_store().add_document(doc_id, doc_name, chunks)
