"""在临时数据目录进行真实上传、检索、追问、反馈和删除验证。"""
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import config, db, rag
from app.main import app
from tools.start_project import prepare_ollama


def main():
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    prepare_ollama()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        with patch.object(config, 'DATA_DIR', root), patch.object(config, 'DB_PATH', root / 'test.db'), patch.object(config, 'UPLOAD_DIR', root / 'uploads'), patch.object(config, 'KB_DIR', root / 'knowledge'), patch.object(rag, '_vector_store', None):
            with TestClient(app) as client:
                text = '《软件工程验证课程》考核说明：平时成绩占23%，实验成绩占27%，期末考试占50%。任课教师为测试教师。资料仅用于自动验证。'
                response = client.post('/api/knowledge/upload', files={'file': ('验证课程.txt', text.encode('utf-8'), 'text/plain')})
                assert response.status_code == 200, response.text
                did = response.json()['id']
                answers = []
                cid = None
                for question in ['软件工程验证课程的考核比例是什么？', '那实验占多少？']:
                    response = client.post('/api/chat', json={'message': question, 'conversation_id': cid, 'use_kb': True})
                    assert response.status_code == 200, response.text
                    data = response.json()
                    cid = data['conversation_id']
                    assert data['sources'] and data['sources'][0]['doc_name'] == '验证课程.txt', '缺少课程来源'
                    answers.append(data['answer'])
                    print(question, data['answer'], flush=True)
                assert '23%' in answers[0] and '27%' in answers[1], '课程比例不符'
                mid = data['message_id']
                assert client.post(f'/api/messages/{mid}/feedback', json={'value': 'helpful'}).status_code == 200
                assert client.get('/api/feedback/summary').json()['helpful'] == 1
                assert len(client.get(f'/api/conversations/{cid}/messages').json()) == 4
                assert client.delete(f'/api/knowledge/documents/{did}').status_code == 200
                assert rag.get_store().chunks == []
                assert client.get('/api/knowledge/documents').json() == []
                assert client.delete(f'/api/conversations/{cid}').status_code == 200
                assert client.get('/api/feedback/summary').json()['helpful'] == 0
    print('真实上传、RAG来源、指代追问、历史记录、反馈及删除检查通过')


if __name__ == '__main__':
    main()
