"""用 JSON 文件保存课堂和小测成绩。适用于单进程本地使用。"""

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4


class LessonStore:
    def __init__(self, path=None, max_items=30):
        if type(max_items) is not int or max_items < 1:
            raise ValueError('max_items 必须是正整数')
        self.path = Path(path) if path is not None else Path(__file__).parent / 'data' / 'lessons.json'
        self.max_items = max_items

    def _read(self):
        # 首次使用时文件可能还不存在，按空课堂列表处理。
        try:
            with self.path.open('r', encoding='utf-8') as file:
                lessons = json.load(file)
        except FileNotFoundError:
            return []
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ValueError(f'课堂文件损坏：{self.path}') from error
        if not isinstance(lessons, list) or not all(isinstance(item, dict) for item in lessons):
            raise ValueError(f'课堂文件格式错误：{self.path}')
        return lessons

    def _write(self, lessons):
        # 先写同目录临时文件，成功关闭后再替换旧文件，降低写入中断造成损坏的风险。
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path.parent,
                                             prefix='.lessons-', suffix='.tmp', delete=False) as file:
                temp_path = Path(file.name)
                json.dump(lessons, file, ensure_ascii=False, indent=2)
            os.replace(temp_path, self.path)
        finally:
            if temp_path is not None:
                temp_path.unlink(missing_ok=True)

    def save(self, lesson: dict) -> dict:
        # 给新课堂分配唯一编号和时间，并只保留最近 max_items 堂。
        if not isinstance(lesson, dict):
            raise ValueError('课堂必须是字典')
        lessons = self._read()
        record = {**lesson, 'id': str(uuid4()),
                  'created_at': datetime.now(timezone.utc).isoformat(), 'attempts': []}
        lessons.append(record)
        self._write(lessons[-self.max_items:])
        return record

    def get(self, lesson_id: str) -> dict | None:
        return next((lesson for lesson in self._read() if lesson.get('id') == lesson_id), None)

    def delete(self, lesson_id: str) -> bool:
        lessons = self._read()
        remaining = [lesson for lesson in lessons if lesson.get('id') != lesson_id]
        if len(remaining) == len(lessons):
            return False
        self._write(remaining)
        return True

    def list_summaries(self) -> list[dict]:
        summaries = []
        for lesson in reversed(self._read()):
            attempts = lesson.get('attempts', [])
            summaries.append({
                'id': lesson['id'], 'title': lesson.get('title', ''),
                'origin': lesson.get('origin', ''), 'created_at': lesson['created_at'],
                'attempt_count': len(attempts),
                'best_score': max((attempt['score'] for attempt in attempts), default=None),
                'total_questions': len(lesson.get('questions', [])),
            })
        return summaries

    def record_attempt(self, lesson_id: str, score: int, total: int) -> dict:
        # 按课堂 ID 找到记录，将新成绩追加到 attempts 后写回磁盘。
        if type(score) is not int or type(total) is not int or total < 1 or not 0 <= score <= total:
            raise ValueError('成绩必须是 0 到 total 之间的整数，total 必须为正整数')
        lessons = self._read()
        lesson = next((item for item in lessons if item.get('id') == lesson_id), None)
        if lesson is None:
            raise KeyError(f'课堂不存在：{lesson_id}')
        attempt = {'score': score, 'total': total, 'created_at': datetime.now(timezone.utc).isoformat()}
        lesson['attempts'].append(attempt)
        self._write(lessons)
        return attempt

    def export_markdown(self, lesson_id: str) -> str | None:
        lesson = self.get(lesson_id)
        if lesson is None:
            return None
        lines = [f"# {lesson.get('title', '课堂')}", '',
                 f"来源：{lesson.get('origin', '')}", '',
                 '## 讲解', '', str(lesson.get('explanation', '')), '',
                 '## 代码例', '', '```python', str(lesson.get('example', '')), '```', '',
                 '## 易错点', '', str(lesson.get('pitfall', '')), '', '## 小测', '']
        for number, question in enumerate(lesson.get('questions', []), 1):
            lines.append(f"{number}. {question.get('prompt', '')}")
            for index, option in enumerate(question.get('options', [])):
                lines.append(f"   - {chr(65 + index)}. {option}")
            lines.append('')
        return '\n'.join(lines)

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)
