"""离线回放 5 份脱敏课表。只读取已保存的模型输出和复核标注，无需密钥。"""

import hashlib
import html
import json
import re
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from learning import filter_grounded_topics, normalize_for_grounding

ROOT = PROJECT / 'docs/evidence/testing/syllabus-20261216'


def read(name):
    return json.loads((ROOT / name).read_bytes())


def compact(text):
    # 仅作对照。消除所有空白可能改变词义，不能视为语义核验。
    plain = html.unescape(re.sub(r'<[^>]*>', ' ', text))
    return re.sub(r'\s+', '', normalize_for_grounding(plain))


def topic_columns(text):
    """仅用于这些固定格式的转换表格，不处理通用 rowspan/colspan 布局。"""
    for table in re.findall(r'<table>(.*?)</table>', text, re.S):
        rows = [re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)
                for tr in re.findall(r'<tr>(.*?)</tr>', table, re.S)]
        for row, cells in enumerate(rows):
            for col, cell in enumerate(cells):
                if compact(cell) in ('topics', 'topics*', 'topics/readings'):
                    yield ' '.join(r[col] for r in rows[row+1:] if len(r) > col)


def evaluate(code, case, labels):
    record = read(code + '.json')
    raw = (PROJECT / case['input']).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == case['sha256'] == record['sha256']
    text = raw.decode('utf-8')
    items = record['raw_candidates']
    assert len(items) == len(labels) <= 20
    # 复现归档时的 v2，不能把新版的输出当作历史实测结果。
    actual, rejected = filter_grounded_topics(items, text, normalizer=normalize_for_grounding)
    assert actual == record['output']['topics'] and rejected == record['output']['rejected']
    flat, _ = filter_grounded_topics(items, text, normalizer=compact)
    columns = [compact(c) for c in topic_columns(text)]
    combined = [item for item in items if item in flat or (
        len(compact(item['source'])) >= 5 and any(compact(item['source']) in c for c in columns))]

    def coverage(kept):
        return len({t for item, mark in zip(items, labels) if item in kept for t in mark['targets']})

    shown = [mark for item, mark in zip(items, labels) if item in actual]
    assert all(type(mark['supported']) is bool for mark in shown)
    return (len(items), len(actual), sum(m['relevant'] for m in shown),
            sum(m['supported'] for m in shown), coverage(actual), len(case['targets']),
            len(flat), coverage(flat), len(combined), coverage(combined))


if __name__ == '__main__':
    labels = read('labels.json')
    results = []
    print('course   raw shown relevant supported covered targets flat_kept flat_cov col_kept col_cov')
    for course, case in read('reference.json').items():
        values = evaluate(course, case, labels[course])
        results.append(values)
        print(course, *values)
    print('TOTAL', *map(sum, zip(*results)))
