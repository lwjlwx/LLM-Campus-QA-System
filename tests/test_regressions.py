import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import config, db, llm, rag
from app.main import app
from app.routers.chat import _canned_answer, _clean_response, _is_meta_question, _retrieval_question


class RegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.override = patch.object(config, 'DB_PATH', Path(self.temp.name) / 'test.db')
        self.override.start()
        db.init_db()
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.override.stop()
        self.temp.cleanup()

    def test_knowledge_questions_not_hardcoded(self):
        for q in ['用勾股定理求两直角边为5和12的斜边', '秦始皇实行了哪些制度', '你好，解释二叉树']:
            self.assertIsNone(_canned_answer(q))
            self.assertFalse(_is_meta_question(q))
        self.assertTrue(_canned_answer('你是谁？'))

    def test_code_math_and_exercises_preserved(self):
        text = '```python\nprint("\\n\\t")\n```\n\\(\\theta + \\nu\\)\n第一题？\n第二题？\n第三题？'
        self.assertEqual(_clean_response(text), text)

    def test_input_validation(self):
        for q in ['   ', '字' * 2001]:
            self.assertEqual(self.client.post('/api/chat', json={'message': q}).status_code, 422)
        self.assertEqual(self.client.post('/api/chat', json={'message': '测试', 'conversation_id': 'missing'}).status_code, 404)

    def test_success_and_failed_stream_history(self):
        with patch.object(llm, 'chat_stream', return_value=iter(['第一段', '第二段'])):
            r = self.client.post('/api/chat/stream', json={'message': '测试问题', 'use_kb': False})
        self.assertIn('"type": "done"', r.text)
        cid = db.list_conversations()[0]['id']
        self.assertEqual(len(db.get_messages(cid)), 2)
        def broken(*args):
            yield '半截'
            raise llm.LLMError('连接中断')
        with patch.object(llm, 'chat_stream', side_effect=broken):
            r = self.client.post('/api/chat/stream', json={'message': '继续', 'conversation_id': cid, 'use_kb': False})
        self.assertIn('"type": "error"', r.text)
        self.assertNotIn('"type": "done"', r.text)
        self.assertEqual(len(db.get_messages(cid)), 2)

    def test_failed_new_stream_has_no_conversation(self):
        with patch.object(llm, 'chat_stream', side_effect=llm.LLMError('不可用')):
            r = self.client.post('/api/chat/stream', json={'message': '测试', 'use_kb': False})
        self.assertIn('"type": "error"', r.text)
        self.assertEqual(db.list_conversations(), [])

    def test_chunk_parameters(self):
        self.assertEqual(rag.split_text('abcdefgh', 4, 0), ['abcd', 'efgh'])
        with self.assertRaises(ValueError):
            rag.split_text('abc', 4, 4)

    def test_empty_upload(self):
        r = self.client.post('/api/knowledge/upload', files={'file': ('empty.txt', b'', 'text/plain')})
        self.assertEqual(r.status_code, 400)

    def test_cloud_stream_eof_and_length(self):
        from unittest.mock import Mock
        for frame in [b'data: {"choices":[{"delta":{"content":"half"}}]}',
                      b'data: {"choices":[{"delta":{},"finish_reason":"length"}]}']:
            response = Mock(status_code=200)
            response.iter_lines.return_value = iter([frame.decode()])
            session = Mock()
            session.post.return_value = response
            with patch.object(config, 'LLM_API_KEY', 'test'), patch.object(llm, '_cloud_api_session', return_value=session):
                with self.assertRaises(llm.LLMError):
                    list(llm._cloud_api_chat_stream([], None, 0))
            response.close.assert_called_once()

    def test_followup_retrieval_and_topic_switch(self):
        history = [{'role': 'user', 'content': 'TCP 和 UDP 有什么区别？'}]
        self.assertIn('TCP', _retrieval_question('它们分别适合什么应用？', history))
        self.assertEqual(_retrieval_question('秦始皇叫什么名字？', history), '秦始皇叫什么名字？')

    def test_vector_write_is_atomic_and_dimension_checked(self):
        store = rag.VectorStore(Path(self.temp.name) / 'vectors')
        with patch.object(llm, 'embed', return_value=[[1, 0]]):
            store.add_document('first', '课程.txt', ['数据结构有栈和队列'])
        with patch.object(llm, 'embed', return_value=[[1, 0, 0]]):
            with self.assertRaises(llm.LLMError):
                store.add_document('bad', '错误.txt', ['维度错误'])
        self.assertEqual(len(store.chunks), 1)
        with patch.object(llm, 'embed', return_value=[[0, 1]]), patch.object(store, '_save', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                store.add_document('failed', '失败.txt', ['保存失败'])
        self.assertEqual(len(store.chunks), 1)
        loaded = rag.VectorStore(store.snapshot_file.parent)
        self.assertEqual(loaded.chunks[0]['doc_id'], 'first')
        self.assertEqual(loaded.delete_document('first'), 1)
        self.assertEqual(rag.VectorStore(store.snapshot_file.parent).chunks, [])

    def test_irrelevant_question_does_not_require_embedding_service(self):
        store = rag.VectorStore(Path(self.temp.name) / 'vectors')
        with patch.object(llm, 'embed', return_value=[[1, 0]]):
            store.add_document('first', '网络.txt', ['TCP提供可靠传输，UDP无连接。'])
        with patch.object(llm, 'embed', side_effect=llm.LLMError('offline')) as embed:
            self.assertEqual(store.search('水的化学式是什么？'), [])
            embed.assert_not_called()

    def test_feedback_only_for_assistant_and_cascade_deletes(self):
        cid, mid = db.save_exchange(None, '问题', '回答', [])
        user_id = db.get_messages(cid)[0]['id']
        self.assertEqual(self.client.post(f'/api/messages/{user_id}/feedback', json={'value': 'helpful'}).status_code, 404)
        self.assertEqual(self.client.post(f'/api/messages/{mid}/feedback', json={'value': 'helpful'}).status_code, 200)
        db.delete_conversation(cid)
        self.assertEqual(db.get_feedback_summary(), {'helpful': 0, 'needs_work': 0})

    def test_cloud_nonstream_errors_never_persist_or_echo_upstream(self):
        from unittest.mock import Mock
        response = Mock(status_code=401, text='secret from upstream')
        session = Mock()
        session.post.return_value = response
        with patch.object(config, 'LLM_API_KEY', 'test'), patch.object(llm, '_cloud_api_session', return_value=session):
            with self.assertRaises(llm.LLMError) as error:
                llm._cloud_api_chat([], None, 0)
        self.assertNotIn('secret', str(error.exception))
        response.close.assert_called_once()
        session.close.assert_called_once()

    def test_invalid_and_truncated_model_response(self):
        from unittest.mock import Mock
        for body in [{'choices': []}, {'choices': [{'message': {'content': None}}]},
                     {'choices': [{'message': {'content': '半截'}, 'finish_reason': 'length'}]}]:
            response = Mock(status_code=200)
            response.json.return_value = body
            session = Mock()
            session.post.return_value = response
            with patch.object(config, 'LLM_API_KEY', 'test'), patch.object(llm, '_cloud_api_session', return_value=session):
                with self.assertRaises(llm.LLMError):
                    llm._cloud_api_chat([], None, 0)

    def test_empty_text_file_rolls_back_upload(self):
        with patch.object(config, 'UPLOAD_DIR', Path(self.temp.name)):
            response = self.client.post('/api/knowledge/upload', files={'file': ('blank.txt', b'   ', 'text/plain')})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.list_documents(), [])

    def test_database_failure_rolls_back_new_vector_chunks(self):
        from unittest.mock import Mock
        store = Mock()
        with patch.object(config, 'UPLOAD_DIR', Path(self.temp.name)), patch.object(rag, 'ingest_file', return_value=1), patch.object(rag, 'get_store', return_value=store), patch.object(db, 'set_document_chunk_count', side_effect=RuntimeError('save failed')):
            response = self.client.post('/api/knowledge/upload', files={'file': ('course.txt', b'valid text', 'text/plain')})
        self.assertEqual(response.status_code, 400)
        self.assertEqual(db.list_documents(), [])
        store.delete_document.assert_called_once()

    def test_corrupt_knowledge_is_reported_not_silently_cleared(self):
        directory = Path(self.temp.name) / 'broken'
        directory.mkdir()
        (directory / 'chunks.json').write_text('[]', encoding='utf-8')
        with self.assertRaises(llm.LLMError):
            rag.VectorStore(directory)


if __name__ == '__main__':
    unittest.main()
