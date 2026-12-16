"""仅用虚构资料测试本地预览和两条 AI 路径。"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from privacy import redact


class RedactTests(unittest.TestCase):
    def test_mixed_syllabus(self):
        raw = ('**Instructor:** Alex Example | Email: alex+lab@example.edu\n'
               '教师姓名：王小明，学号：S1234567\nOffice Phone: +86 577 1234 5678\n'
               'Student ID: 1234567\nCall (202) 555-0123 or +86 138 0000 0000')
        safe, counts = redact(raw)
        self.assertEqual(counts, {'NAME': 2, 'STUDENT_ID': 2, 'EMAIL': 1, 'PHONE': 3})
        self.assertEqual(safe, '**Instructor:** [NAME] | Email: [EMAIL]\n'
                         '教师姓名：[NAME]，学号：[STUDENT_ID]\nOffice Phone: [PHONE]\n'
                         'Student ID: [STUDENT_ID]\nCall [PHONE] or [PHONE]')
        self.assertEqual(redact(safe), (safe, {}))

    def test_avoid_course_content(self):
        raw = ('Course Name: Python\nCPS 3320 W02 | 2026-12-16 | 10:00–11:30\n'
               'Attendance 10% / Labs 40% / Final 50%\nISBN 9780134802213\n'
               'Instructor Name:\nChapter 3: Lists, Files and Loops\n@dataclass\n')
        self.assertEqual(redact(raw), (raw, {}))

    def test_repeated_contacts_and_inline_fields(self):
        text = 'Instructor Name: Example, A. Email: a@example.org\nContact a@example.org'
        self.assertEqual(redact(text), ('Instructor Name: [NAME] Email: [EMAIL]\n'
                                       'Contact [EMAIL]', {'EMAIL': 2, 'NAME': 1}))

    def test_contact_in_paragraph(self):
        text = 'Contact Dr. Alex Example (a@example.org) about grades. Read Dr. Smith’s book.'
        self.assertEqual(redact(text), ('Contact [NAME] ([EMAIL]) about grades. Read Dr. Smith’s book.',
                                       {'EMAIL': 1, 'NAME': 1}))


@patch('learning.ask_json')
class PrivacyFlowTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.file = Path(tmp.name) / 'lessons.json'
        self.client = create_app(self.file).test_client()

    def scan(self, mode, **fields):
        response = self.client.post('/api/learn/privacy', json={'mode': mode, **fields})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['Cache-Control'], 'no-store')
        return response.json

    def test_preview_without_external_call_or_storage(self, ai):
        result = self.scan('lesson', material='Student ID: 1234567',
                           topic='Loops', question='Email: a@example.org')
        self.assertEqual(result['counts'], {'STUDENT_ID': 1, 'EMAIL': 1})
        self.assertNotIn('1234567', str(result))
        self.assertNotIn('a@example.org', str(result))
        ai.assert_not_called()
        self.assertFalse(self.file.exists())

    def test_bounds(self, ai):
        self.assertEqual(len(self.scan('topics', material='x'*80000)['fields']['material']), 80000)
        for data in ([], {}, {'mode': 'topics', 'material': '  '},
                     {'mode': 'topics', 'material': 'x'*80001}, {'mode': 'lesson', 'topic': 2}):
            self.assertEqual(self.client.post('/api/learn/privacy', json=data).status_code, 400)
        ai.assert_not_called()

    def test_reject_missing_or_stale_confirmation(self, ai):
        review = self.scan('lesson', topic='Lists', material='Lesson 1')
        payload = {**review['fields'], 'confirmed': True, 'token': review['token']}
        for diff in ({'confirmed': False}, {'confirmed': 1}, {'token': None}, {'token': '坏'},
                     {'material': 'other'}, {'topic': 'other'}, {'question': 'a@example.org'}):
            response = self.client.post('/api/learn/lesson', json={**payload, **diff})
            self.assertEqual(response.status_code, 400)
        for data in (payload, {'material': 'a@example.org'}):
            self.assertEqual(self.client.post('/api/learn/topics', json=data).status_code, 400)
        ai.assert_not_called()

    def test_topics_use_only_reviewed_text(self, ai):
        review = self.scan('topics', material='Instructor: Example\nChapter 6 Functions')
        ai.return_value = {'topics': [{'title': 'Functions', 'source': 'Chapter 6 Functions'}]}
        response = self.client.post('/api/learn/topics', json={
            **review['fields'], 'confirmed': True, 'token': review['token']})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ai.call_args.args[1], {'material': 'Instructor: [NAME]\nChapter 6 Functions'})

    def test_lesson_checks_all_three_fields_on_rescan(self, ai):
        first = self.scan('lesson', topic='Loops', material='Email: a@example.org')
        review = self.scan('lesson', **{**first['fields'], 'topic': 'Loops 13800000000',
                                        'question': '学号：1234567'})
        ai.return_value = {'title': 'Loops', 'example': 'print(0)', 'explanation': 'Zero',
                           'pitfall': 'None', 'questions': [{'prompt': 'Output?', 'correct': 0,
                           'options': list('0123'), 'explanation': 'Zero'}]}
        response = self.client.post('/api/learn/lesson', json={
            **review['fields'], 'confirmed': True, 'token': review['token']})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ai.call_args.args[1], {'material': 'Email: [EMAIL]',
                         'topic': 'Loops [PHONE]', 'student_question': '学号：[STUDENT_ID]'})
