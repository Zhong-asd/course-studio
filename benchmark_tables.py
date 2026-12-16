"""离线比较两份固定大纲上的历史 v2 和当前课表匹配规则。"""
import hashlib

from benchmark_syllabus import PROJECT, read
from learning import filter_grounded_topics, normalize_for_grounding


def evaluate(course, case, labels):
    saved = read(course + '.json')
    raw = (PROJECT / case['input']).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == case['sha256'] == saved['sha256']
    text = raw.decode('utf-8')
    items = saved['raw_candidates']
    assert len(items) == len(labels) <= 20
    old, rejected = filter_grounded_topics(items, text, normalizer=normalize_for_grounding)
    assert old == saved['output']['topics'] and rejected == saved['output']['rejected']
    new, _ = filter_grounded_topics(items, text)

    def covered(kept):
        # 一条候选可对应多个参考项。同一个参考项只计一次。
        return len({target for item, mark in zip(items, labels) if item in kept
                    for target in mark['targets']})

    return len(items), len(old), len(new), covered(old), covered(new), len(case['targets'])


if __name__ == '__main__':
    reference, labels = read('reference.json'), read('labels.json')
    print('course raw kept_v2 kept_v3 covered_v2 covered_v3 targets')
    rows = []
    for code in ('CPS3320', 'BIO1300'):
        rows.append(evaluate(code, reference[code], labels[code]))
        print(code, *rows[-1])
    print('TOTAL', *map(sum, zip(*rows)))
