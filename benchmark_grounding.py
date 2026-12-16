"""固定人工标注样本：比较 v1 与 v2 引用匹配，非真实模型评测。"""

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from learning import filter_grounded_topics, normalize_for_grounding, normalize_strict

material = (PROJECT / 'samples' / 'sample_python_loops.md').read_text(encoding='utf-8')
# 布尔值是人工标注：True 为有依据，False 为虚构。
cases = [
    ('verbatim', 'for loop', '**for 循环**会依次取出序列中的元素。', True),
    ('verbatim', 'output', '预期输出是 6。', True),
    ('format removed', 'bold', 'for 循环会依次取出序列中的元素。', True),
    ('format removed', 'backticks', 'range(start, stop) 包含 start，不包含 stop。', True),
    ('format removed', 'heading', 'Python 循环与递归学习笔记', True),
    ('format removed', 'list', '使用循环逐项处理数据。', True),
    ('case variation', 'loop', 'for loop 基础', True),
    ('punctuation', 'call stack', '课堂中称这一过程为 "Call Stack":记录尚未返回的调用。', True),
    ('fabricated', 'wrong output', '预期输出是 100。', False),
    ('fabricated', 'wrong rule', '递归不需要基本情况。', False),
    ('fabricated', 'absent topic', '该课程教授量子计算。', False),
]


def evaluate(normalizer):
    decisions = []
    for category, title, source, grounded in cases:
        accepted, _ = filter_grounded_topics([{'title': title, 'source': source}], material, normalizer)
        decisions.append((category, grounded, bool(accepted)))
    good = sum(grounded and accepted for _, grounded, accepted in decisions)
    rejected_good = sum(grounded and not accepted for _, grounded, accepted in decisions)
    rejected_fake = sum(not grounded and not accepted for _, grounded, accepted in decisions)
    return good, rejected_good, rejected_fake, decisions


def main():
    strict = evaluate(normalize_strict)
    improved = evaluate(normalize_for_grounding)
    print('Grounding benchmark (fixed, manually labelled synthetic examples)')
    print(f"Cases: {len(cases)}; valid: {sum(case[3] for case in cases)}; fabricated: {sum(not case[3] for case in cases)}")
    print('Method       Valid accepted  Valid rejected  Fabricated blocked')
    for label, result in [('v1 strict', strict), ('v2 markdown', improved)]:
        print(f'{label:<12} {result[0]:>14}  {result[1]:>14}  {result[2]:>18}')
    print('\nCase                          Expected    v1       v2')
    for case, old, new in zip(cases, strict[3], improved[3]):
        label = f'{case[0]} / {case[1]}'
        print(f"{label:<28} {'valid' if case[3] else 'fake':<10} {'accept' if old[2] else 'reject':<8} {'accept' if new[2] else 'reject'}")
    print('\nCounts describe only these examples; substring matching does not prove semantic truth.')


if __name__ == '__main__':
    main()
