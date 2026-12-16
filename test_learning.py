"""用 Flask 测试客户端与模拟 AI 验证接口。"""

import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ai_service import AIError
from app import create_app
from learning import filter_grounded_topics

PROJECT = Path(__file__).resolve().parents[1]
AI_SETTINGS = {'DEEPSEEK_API_KEY': 'test-key', 'DEEPSEEK_MODEL': 'deepseek-chat',
               'DEEPSEEK_BASE_URL': 'https://example.invalid'}
VALID_LESSON = {
    'title': '循环', 'explanation': '逐步累加', 'example': 'print(1)', 'pitfall': '检查缩进',
    'questions': [{'prompt': '结果？', 'options': ['1', '2', '3', '4'],
                   'correct': 0, 'explanation': '结果是 1'}],
}


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=PROJECT)
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'lessons.json'
        app = create_app(store_path=self.path)
        app.config['TESTING'] = True
        self.client = app.test_client()

    def demo(self):
        response = self.client.post('/api/learn/demo')
        self.assertEqual(response.status_code, 200)
        return response.get_json()

    def reviewed_post(self, mode, **fields):
        result = self.client.post('/api/learn/privacy', json={'mode': mode, **fields})
        self.assertEqual(result.status_code, 200)
        return self.client.post('/api/learn/' + mode, json={
            **result.json['fields'], 'token': result.json['token'], 'confirmed': True,
        })

    def test_home_and_ai_status(self):
        for path, marker, active in [('/', '01 / 课程材料', 'studio'),
                                     ('/lab', '交互实验室', 'lab'),
                                     ('/history', '历史课堂', 'history')]:
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertEqual(page.status_code, 200)
                html = page.get_data(as_text=True)
                self.assertIn(marker, html)
                self.assertIn(f'data-page="{active}" aria-current="page"', html)
                self.assertEqual(html.count('aria-current="page"'), 1)
        with patch('app.config', return_value={'DEEPSEEK_API_KEY': ''}):
            response = self.client.get('/api/ai/status')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {'configured': False})

    def test_demo_hides_answers_and_quiz_scores(self):
        lesson = self.demo()
        for question in lesson['questions']:
            self.assertNotIn('correct', question)
            self.assertNotIn('explanation', question)
        response = self.client.post('/api/learn/quiz', json={'id': lesson['id'], 'answers': [0, 2, 1]})
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertEqual((result['score'], result['total']), (3, 3))
        self.assertEqual(len(result['feedback']), 3)
        self.assertTrue(all(row['passed'] for row in result['feedback']))

    def test_incomplete_and_invalid_quiz_answers(self):
        lesson = self.demo()
        for answers in ([0, 2], [0, 2, 4], [0, -1, 1], [True, 2, 1], None):
            with self.subTest(answers=answers):
                response = self.client.post('/api/learn/quiz', json={'id': lesson['id'], 'answers': answers})
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get('/api/learn/lessons').get_json()['lessons'][0]['attempt_count'], 0)

    def test_history_reload_and_markdown_export(self):
        lesson = self.demo()
        lesson_id = lesson['id']
        self.client.post('/api/learn/quiz', json={'id': lesson_id, 'answers': [0, 0, 1]})
        history = self.client.get('/api/learn/lessons').get_json()['lessons']
        self.assertEqual((history[0]['id'], history[0]['attempt_count'], history[0]['best_score']), (lesson_id, 1, 2))
        reopened = create_app(self.path).test_client().get('/api/learn/lessons/' + lesson_id)
        self.assertEqual(reopened.get_json(), lesson)
        exported = self.client.get('/api/learn/lessons/' + lesson_id + '/export').get_json()
        self.assertTrue(exported['filename'].endswith('.md'))
        self.assertIn(lesson['title'], exported['markdown'])
        self.assertIn(lesson['questions'][0]['prompt'], exported['markdown'])
        self.assertNotIn('结束值不包含在序列中', exported['markdown'])

    def test_unknown_lesson_returns_404(self):
        for url in ('/api/learn/lessons/missing', '/api/learn/lessons/missing/export'):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post('/api/learn/quiz', json={'id': 'missing', 'answers': []}).status_code, 404)

    def test_grounded_topics_and_hallucinations(self):
        material = (PROJECT / 'samples' / 'sample_python_loops.md').read_text(encoding='utf-8')
        items = [{'title': '循环', 'source': 'for 循环会依次取出序列中的元素。'},
                 {'title': '函数', 'source': 'range(start, stop) 包含 start，不包含 stop。'},
                 {'title': '虚构', 'source': 'Python 循环自动修复所有错误。'},
                 {'title': '太短', 'source': '**for**'}]
        accepted, rejected = filter_grounded_topics(items, material)
        self.assertEqual(accepted, items[:2])
        self.assertEqual(rejected, 2)
        with patch('learning.ask_json', return_value={'topics': items}):
            response = self.reviewed_post('topics', material=material)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()['rejected'], 2)

    def test_generated_lesson_is_validated_and_hides_answers(self):
        with patch('learning.ask_json', return_value=VALID_LESSON):
            response = self.reviewed_post('lesson', topic='循环')
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('correct', response.get_json()['questions'][0])
        self.assertEqual(len(self.client.get('/api/learn/lessons').get_json()['lessons']), 1)

    def test_ai_failure_and_missing_fields_return_502(self):
        with patch('learning.ask_json', side_effect=AIError('模拟连接失败')):
            self.assertEqual(self.reviewed_post('topics', material='有效的课程材料').status_code, 502)
        with patch('learning.ask_json', return_value={'title': '缺少其他字段'}):
            self.assertEqual(self.reviewed_post('lesson', topic='循环').status_code, 502)
        with patch('learning.ask_json', return_value={'topics': '错误类型'}):
            self.assertEqual(self.reviewed_post('topics', material='有效的课程材料').status_code, 502)

    def test_truncated_ai_response_returns_502(self):
        payload = {'choices': [{'finish_reason': 'length', 'message': {'content': '{}'}}]}
        response_bytes = json.dumps(payload).encode('utf-8')
        with patch('ai_service.config', return_value=AI_SETTINGS), patch('ai_service.urlopen', return_value=io.BytesIO(response_bytes)):
            response = self.reviewed_post('lesson', topic='循环')
        self.assertEqual(response.status_code, 502)
        self.assertIn('截断', response.get_json()['error'])

    def test_empty_and_overlong_inputs_return_400(self):
        for payload in ({'topic': ''}, {'topic': 'x' * 151}, {'topic': 'x', 'material': 'x' * 80001}):
            with self.subTest(payload_length=len(str(payload))):
                self.assertEqual(self.client.post('/api/learn/lesson', json=payload).status_code, 400)
        self.assertEqual(self.client.post('/api/learn/topics', json={'material': ''}).status_code, 400)
        self.assertEqual(self.client.post('/api/learn/topics', json={'material': 'x' * 80001}).status_code, 400)

    def test_trace_endpoint(self):
        result = self.client.post('/api/learn/trace', json={'kind': 'loop', 'n': 3})
        self.assertEqual(result.get_json()['steps'][-1]['value'], 6)
        self.assertEqual(self.client.post('/api/learn/trace', json={'kind': 'loop', 'n': True}).status_code, 400)

    def test_demo_variants_and_invalid_key(self):
        for key, title, answers in [('loop', '循环', [0, 2, 1]), ('recursion', '递归', [1, 0, 2]), ('dict', '字典', [1, 0, 2])]:
            with self.subTest(key=key):
                response = self.client.post('/api/learn/demo', json={'topic_key': key})
                self.assertEqual(response.status_code, 200)
                lesson = response.get_json()
                self.assertIn(title, lesson['title'])
                self.assertEqual(len(lesson['questions']), 3)
                self.assertTrue(all('correct' not in q and 'explanation' not in q for q in lesson['questions']))
                self.assertEqual(self.client.post('/api/learn/quiz', json={'id': lesson['id'], 'answers': answers}).get_json()['score'], 3)
        for key in ('unknown', None, [], 1):
            with self.subTest(key=key):
                self.assertEqual(self.client.post('/api/learn/demo', json={'topic_key': key}).status_code, 400)

    def test_sample_allowlist_and_path_traversal(self):
        for name in ('sample_python_loops.md', 'sample_syllabus_cs101.md'):
            with self.subTest(name=name):
                response = self.client.get('/api/learn/samples/' + name)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.get_json(), {'name': name, 'content': (PROJECT / 'samples' / name).read_text(encoding='utf-8')})
        for path in ('/api/learn/samples/README.md', '/api/learn/samples/..%2FREADME.md', '/api/learn/samples/%2e%2e%2f.env'):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_delete_lesson_endpoint(self):
        lesson_id = self.demo()['id']
        response = self.client.delete('/api/learn/lessons/' + lesson_id)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {'deleted': True})
        self.assertEqual(self.client.get('/api/learn/lessons/' + lesson_id).status_code, 404)
        self.assertEqual(self.client.delete('/api/learn/lessons/' + lesson_id).status_code, 404)


if __name__ == '__main__':
    unittest.main()
