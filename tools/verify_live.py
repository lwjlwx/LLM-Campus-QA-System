"""用临时数据库检查真实模型，避免把测试对话写入用户的历史记录。"""
import json
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import config, db, llm
from app.main import app


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    with tempfile.TemporaryDirectory() as directory, patch.object(config, "DB_PATH", Path(directory) / "live.db"):
        db.init_db()
        with TestClient(app) as client:
            cid = None
            questions = ["用勾股定理求直角边为5和12的斜边，展示公式。", "为什么不能把两条直角边直接相加？", "换个话题，只回答秦始皇的名字，不要补充其他话题。"]
            results = []
            for question in questions:
                start = time.monotonic()
                response = client.post("/api/chat/stream", json={"message": question, "conversation_id": cid, "use_kb": False})
                frames = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
                error = next((f["message"] for f in frames if f["type"] == "error"), None)
                done = next((f for f in frames if f["type"] == "done"), None)
                if error or not done:
                    print(json.dumps({"ok": False, "error": error or "请求失败", "status": response.status_code}, ensure_ascii=False))
                    return 1
                cid = next(f["conversation_id"] for f in frames if f["type"] == "meta")
                answer = done["content"]
                print(json.dumps({"question": question, "answer": answer, "seconds": round(time.monotonic() - start, 2)}, ensure_ascii=False), flush=True)
                results.append(answer)
            assert "13" in results[0], "斜边计算结果不符"
            assert "嬴政" in results[2], "姓名回答不符"
            assert "勾股" not in results[2], "切换话题后混入旧内容"
            assert len(db.get_messages(cid)) == 6, "历史记录未保存完整"
            print("真实模型：计算、追问、话题切换及历史保存检查通过")
            return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except llm.LLMError as exc:
        print(str(exc))
        raise SystemExit(1)
