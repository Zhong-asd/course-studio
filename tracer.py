"""逐步生成循环累加和递归阶乘的演示状态。"""

from dataclasses import asdict, dataclass


@dataclass
class TraceStep:
    # 一步的说明、元素或调用栈、当前结果，以及前端应高亮的代码行。
    label: str
    stack: list
    value: int | None
    line: int


def iter_trace(kind: str, n: int):
    # bool 也是 int 的子类，所以用 type(n) is int 排除 True 和 False。
    if type(n) is not int or not 1 <= n <= 8 or kind not in ('loop', 'recursion'):
        raise ValueError('演示类型无效，或 n 不是 1 到 8 的整数')

    if kind == 'loop':
        total = 0
        # yield 每次交出一个状态。生成器恢复时从上次暂停处继续。
        yield TraceStep('初始化 total = 0', [], total, 1)
        for i in range(1, n + 1):
            before = total
            total += i
            yield TraceStep(f'i = {i}：total = {before} + {i} = {total}',
                            list(range(1, i + 1)), total, 3)
    else:
        # 用列表模拟递归调用栈，不执行网页中展示的 Python 代码。
        stack = []
        for i in range(n, 0, -1):
            stack.append(f'factorial({i})')
            suffix = '：到达终止条件，返回 1' if i == 1 else f'，等待 factorial({i-1})'
            # copy 保留当前快照，后续出栈不会改变已生成的步骤。
            yield TraceStep(f'进入 factorial({i})' + suffix, stack.copy(), None, 3 if i == 1 else 4)
        total = 1
        stack.pop()
        for i in range(2, n + 1):
            total *= i
            stack.pop()
            yield TraceStep(f'factorial({i}) 返回 {total}', stack.copy(), total, 4)
        yield TraceStep(f'最终结果：{total}', [], total, 6)


def build_trace(kind: str, n: int) -> list[dict]:
    # 将所有步骤转为字典列表发给网页，网页切换显示的当前步骤。
    return [asdict(step) for step in iter_trace(kind, n)]
