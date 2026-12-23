"""知识库接口：课程资料上传、管理、示例导入。"""
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile, File

from .. import config, db, llm, rag

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


def _rollback_document(doc_id, indexed):
    if doc_id:
        if indexed:
            rag.get_store().delete_document(doc_id)
        db.delete_document(doc_id)


@router.post("/upload")
def upload(file: UploadFile = File(...)):
    filename = file.filename or "未命名文件"
    ext = Path(filename).suffix.lower()
    if ext not in rag.SUPPORTED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型 {ext}，支持：{'、'.join(sorted(rag.SUPPORTED_EXT))}")

    config.ensure_dirs()
    dest = config.UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    content = file.file.read(10 * 1024 * 1024 + 1)
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="资料不能超过 10 MB")
    if not content:
        raise HTTPException(status_code=400, detail="不能上传空文件")
    dest.write_bytes(content)

    doc_id = None
    indexed = False
    try:
        doc_id = db.add_document(filename, 0, len(content))
        chunk_count = rag.ingest_file(dest, doc_id, filename)
        indexed = True
        db.set_document_chunk_count(doc_id, chunk_count)
    except llm.LLMError as exc:
        _rollback_document(doc_id, indexed)
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:  # 解析失败等
        _rollback_document(doc_id, indexed)
        raise HTTPException(status_code=400, detail=f"文档解析失败：{exc}") from exc
    finally:
        dest.unlink(missing_ok=True)  # 向量化完成后删除原始文件

    doc = db.get_document(doc_id)
    return {"id": doc_id, "filename": filename, "chunk_count": chunk_count,
            "size": doc["size"] if doc else len(content)}


@router.get("/documents")
def documents():
    return db.list_documents()


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: str):
    doc = db.get_document(doc_id)
    if doc is None:
        raise HTTPException(status_code=404, detail="文档不存在")
    rag.get_store().delete_document(doc_id)
    db.delete_document(doc_id)
    return {"deleted": doc_id}


@router.post("/import-sample")
def import_sample():
    """一键导入 data/sample 下的示例课程资料，便于演示 RAG 效果。"""
    config.ensure_dirs()
    files = sorted(config.SAMPLE_DIR.glob("*"))
    files = [f for f in files if f.suffix.lower() in rag.SUPPORTED_EXT]
    if not files:
        return {"imported": [], "message": "data/sample 目录下没有示例文件"}

    existing_names = {d["filename"] for d in db.list_documents()}
    imported = []
    failed = []
    first_error = None
    for f in files:
        if f.name in existing_names:
            continue
        doc_id = None
        indexed = False
        try:
            doc_id = db.add_document(f.name, 0, f.stat().st_size)
            chunk_count = rag.ingest_file(f, doc_id, f.name)
            indexed = True
            db.set_document_chunk_count(doc_id, chunk_count)
            imported.append({"filename": f.name, "chunk_count": chunk_count})
            existing_names.add(f.name)
        except Exception as exc:
            _rollback_document(doc_id, indexed)
            first_error = first_error or str(exc)
            failed.append({"filename": f.name, "error": str(exc)})
            continue

    if not imported and first_error:
        raise HTTPException(status_code=503, detail=f"示例资料导入失败：{first_error}")
    if not imported:
        return {"imported": [], "message": "示例资料已导入过，无需重复导入"}
    return {"imported": imported, "failed": failed}
