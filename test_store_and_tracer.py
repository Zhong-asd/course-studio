"""测试演示轨迹与本地持久化，所有文件使用临时目录。"""

import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from lesson_store import LessonStore
from tracer import TraceStep, build_trace, iter_trace

PROJECT = Path(__file__).resolve().parents[1]
LESSON = {
    'title': '测试课堂', 'origin': '虚构样本', 'explanation': '示例讲解',
    'example': 'print(1)', 'pitfall': '检查缩进',
    'questions': [{'prompt': '结果是什么？', 'options': ['1', '2', '3', '4'],
                   'correct': 0, 'explanation': '结果是 1'}],
}


class TracerTests(unittest.TestCase):
    def test_loop_values(self):
        for n in (1, 3, 8):
            with self.subTest(n=n):
                steps = build_trace('loop', n)
                self.assertEqual(steps[0]['value'], 0)
                self.assertEqual(steps[-1]['value'], n * (n + 1) // 2)
                self.assertEqual(len(steps), n + 1)

    def test_recursion_values_and_boundaries(self):
        for n in (1, 3, 5, 8):
            with self.subTest(n=n):
                steps = list(iter_trace('recursion', n))
                self.assertTrue(all(isinstance(step, TraceStep) for step in steps))
                self.assertEqual(steps[-1].value, math.factorial(n))
                self.assertEqual(steps[-1].stack, [])

    def test_invalid_inputs(self):
        for kind, n in [('loop', 0), ('loop', 9), ('loop', 1.5), ('loop', True),
                        ('loop', '3'), ('unknown', 3)]:
            with self.subTest(kind=kind, n=n), self.assertRaises(ValueError):
                build_trace(kind, n)

    def test_line_numbers_match_displayed_code(self):
        self.assertEqual([step['line'] for step in build_trace('loop', 3)], [1, 3, 3, 3])
        self.assertEqual([step['line'] for step in build_trace('recursion', 3)], [4, 4, 3, 4, 4, 6])
        for kind in ('loop', 'recursion'):
            for n in (1, 8):
                with self.subTest(kind=kind, n=n):
                    self.assertTrue(all(type(step['line']) is int and 1 <= step['line'] <= (4 if kind == 'loop' else 6) for step in build_trace(kind, n)))


class LessonStoreTests(unittest.TestCase):
    def setUp(self):
        # 放在项目内以兼容受限环境；不使用项目的真实 data 目录。
        self.temp = tempfile.TemporaryDirectory(dir=PROJECT)
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'lessons.json'

    def test_restart_preserves_lesson_attempt_and_export(self):
        original = LessonStore(self.path)
        saved = original.save(LESSON)
        attempt = original.record_attempt(saved['id'], 1, 1)
        exported = original.export_markdown(saved['id'])
        reopened = LessonStore(self.path)
        stored = reopened.get(saved['id'])
        self.assertEqual(stored['title'], LESSON['title'])
        self.assertEqual(stored['questions'], LESSON['questions'])
        self.assertEqual(stored['attempts'], [attempt])
        self.assertEqual(reopened.export_markdown(saved['id']), exported)
        for text in ('示例讲解', 'print(1)', '检查缩进', '结果是什么？'):
            self.assertIn(text, exported)
        self.assertNotIn('结果是 1', exported)
        summary = reopened.list_summaries()[0]
        self.assertEqual((summary['attempt_count'], summary['best_score'], summary['total_questions']), (1, 1, 1))

    def test_evicts_oldest_and_orders_recent_first(self):
        store = LessonStore(self.path, max_items=2)
        first = store.save({**LESSON, 'title': 'first'})
        second = store.save({**LESSON, 'title': 'second'})
        third = store.save({**LESSON, 'title': 'third'})
        self.assertIsNone(store.get(first['id']))
        self.assertEqual([row['id'] for row in store.list_summaries()], [third['id'], second['id']])

    def test_corrupt_json_reports_error_without_overwrite(self):
        self.path.write_text('{broken', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, '损坏'):
            LessonStore(self.path).list_summaries()
        self.assertEqual(self.path.read_text(encoding='utf-8'), '{broken')

    def test_delete_persists_and_missing_preserves_file(self):
        store = LessonStore(self.path)
        first, second = store.save(LESSON), store.save(LESSON)
        self.assertTrue(store.delete(first['id']))
        reopened = LessonStore(self.path)
        self.assertIsNone(reopened.get(first['id']))
        self.assertIsNotNone(reopened.get(second['id']))
        before = self.path.read_bytes()
        self.assertFalse(reopened.delete('missing'))
        self.assertEqual(self.path.read_bytes(), before)
        with patch('lesson_store.os.replace', side_effect=OSError('replace failed')):
            with self.assertRaises(OSError):
                reopened.delete(second['id'])
        self.assertEqual(self.path.read_bytes(), before)


if __name__ == '__main__':
    unittest.main()
