"""从转换后的课表中恢复连续引文，不执行 HTML，也不请求外部服务。"""

import re
from html import unescape
from html.parser import HTMLParser


ADMIN = re.compile(
    r"\b(?:attendance (?:policy|requirements?)|office hours|no classes|due dates?"
    r"|grading (?:policy|scale|criteria|breakdown)|assessment (?:weights?|policy|criteria)"
    r"|(?:final |group |student )?project (?:presentations?|demonstrations?|showcase)"
    r"|group presentations?|mid[- ]?term(?: exam(?:ination)?)?|final exam(?:ination)?"
    r"|exam (?:schedule|dates?)|quiz(?:zes)? \d+|(?:assignments?|homework) due)\b"
    r"|(?:^|\s)(?:exams?|quizzes|homework|labs?|assignments?|final project|participation|attendance)"
    r"[\s:()0-9/.-]*\d+\s*(?:%|points?\b)"
    r"|出勤率?要求|迟交政策|作业截止日期|评分(?:政策|标准|比例|细则)|成绩(?:构成|占比|评定)"
    r"|(?:期中|期末)(?:考|测验)|考试(?:安排|日期|时间)|项目(?:展示|演示|答辩)|小组展示|作业截止",
    re.I,
)
ADMIN_ONLY = re.compile(
    r"(?:exams?|quizzes|quiz|written exam|assignments?|final project|grading|assessment|labs?"
    r"|deadlines?|attendance|class participation|(?:exam|quiz)\s+(?:\d+|[ivx]+)"
    r"|(?:[a-z/-]+ ){0,4}(?:visit|field trip|break|holiday|reading week|orientation week)"
    r"|(?:[a-z/-]+ ){1,4}week|(?:[\u4e00-\u9fff/]{0,14})(?:参观周|活动周|参访安排|放假安排)"
    r"|考试|测验|作业|期末项目|评分|考核安排|课程安排|出勤率?|考勤|课堂参与|截止日期)"
    r"(?:\s*[:：-]?\s*\d+(?:\.\d+)?\s*[%％])?[.!。]?", re.I,
)
TOPIC_HEADER = re.compile(
    r"(?:topics?|subjects?|course content|lecture topics?|教学内容|课程内容|主题|知识点)"
    r"(?:\s*[/&]\s*readings?)?\*?", re.I,
)
NEW_UNIT = re.compile(r"^(?:(?:week|unit)\s*\d+|\d+(?:/ch\d+)?|第\s*\d+\s*周)$", re.I)
WEIGHT = re.compile(r'\d+(?:\.\d+)?\s*(?:[%％]|points?)', re.I)
TABLE = re.compile(r"<table\b[^>]*>.*?</table\s*>", re.I | re.S)
SYMBOL = re.compile(r'(?<![a-z0-9_])[a-z](?![a-z0-9_])', re.I | re.ASCII)
GENERIC = re.compile(
    r'(?:(?:chapter|unit|week)\s*\d+\s*[:.-]?\s*)?(?:advanced\s*topics?|overview|introduction|review)',
    re.I,
)


def administrative(text):
    text = ' '.join(text.casefold().split())
    return bool(ADMIN.search(text) or ADMIN_ONLY.fullmatch(text))


def teaching_candidate(title, source):
    """排除日程、空泛章名及引文缺少并列字母符号的标题，不做通用语义判断。"""
    if administrative(title) or administrative(source) or GENERIC.fullmatch(source):
        return False
    # 只检查并列符号，避免把英语冠词 a、代词 I 当成数学符号。
    symbols = set(SYMBOL.findall(title.casefold())) - {'a', 'i'}
    return len(symbols) < 2 or symbols.issubset(SYMBOL.findall(source.casefold()))


def _span(value):
    # 转换器通常输出 1。限制异常值，避免为一个损坏的单元格扩展整张表。
    return max(1, min(64, int(value))) if value and re.fullmatch(r'[0-9]{1,3}', value) else 1


class _Rows(HTMLParser):
    """只记录单元格文本及逻辑列号，跨行占位不重复抄写。"""

    def __init__(self):
        super().__init__()
        self.rows = []
        self.occupied = {}
        self.cell = None
        self.column = 0
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style'):
            self.hidden = True
        elif tag == 'tr':
            self.rows.append({})
            self.cell = None
            self.column = 0
        elif tag in ('td', 'th') and self.rows:
            attrs = dict(attrs)
            while self.occupied.get(self.column, 0) >= len(self.rows):
                self.column += 1
            self.cell = []
            self.rows[-1][self.column] = self.cell
            width = _span(attrs.get('colspan'))
            height = _span(attrs.get('rowspan'))
            if height > 1:
                for col in range(self.column, self.column + width):
                    self.occupied[col] = len(self.rows) + height - 1
            self.column += width
        elif tag == 'br' and self.cell is not None:
            self.cell.append(' ')

    def handle_endtag(self, tag):
        if tag in ('script', 'style'):
            self.hidden = False
        if tag in ('td', 'th', 'tr'):
            self.cell = None

    def handle_data(self, data):
        if self.cell is not None and not self.hidden:
            self.cell.append(data)


def _passages(table):
    """单元格可独立引用。只在同一主题列恢复断行，不横跨新周次或其他表格。"""
    parser = _Rows()
    try:
        parser.feed(table)
        parser.close()
    except (AssertionError, ValueError):
        # 损坏的 HTML 声明不应让整次主题请求失败。
        return
    topic_col = None
    has_header = False
    run = []
    for cells in parser.rows:
        row = {i: ''.join(parts).strip() for i, parts in cells.items()}
        if not has_header and any(WEIGHT.fullmatch(s) for s in row.values()):
            # 没有教学列的评分表不能作为主题出处。
            yield ' '.join(run)
            run = []
            continue
        header = next((i for i, s in row.items() if TOPIC_HEADER.fullmatch(s)), None)
        if header is not None:
            yield ' '.join(run)
            run = []
            topic_col = header
            has_header = True
            continue
        # 课表跨页后可能不再重复标题。取首个有内容的列，不能把作业列混进主题。
        if topic_col is None:
            topic_col = next((i for i, s in row.items() if s), None)
        value = row.get(topic_col, '')
        first = row.get(0, '')
        non_topic = administrative(value)
        starts_unit = any(i < topic_col and NEW_UNIT.fullmatch(s)
                          for i, s in row.items()) if topic_col is not None else False
        if starts_unit or non_topic:
            yield ' '.join(run)
            run = []
        if value and not non_topic:
            run.append(value)
        elif non_topic:
            # 含考核信息的单元格也可能有教学短语，只准引用本格内容。
            yield value
        for i, text in row.items():
            if text and i != topic_col:
                yield text
        # 例如周次格误含 “10 Cell”，相邻主题格只留下 “cycle”。
        if topic_col == 1 and value:
            spill = re.fullmatch(r'\d+\s+([a-zA-Z]{2,})', first)
            if spill:
                yield spill[1] + ' ' + value
    if run:
        yield ' '.join(run)


def make_matcher(material, normalize):
    """普通段落沿用 Markdown 检查，只有表格文本允许忽略 OCR 插入或遗漏的空白。"""
    # 普通段落与表格分别处理，避免把不相邻的材料拼成不存在的引用。
    plain = []
    tables = []
    start = 0
    for match in TABLE.finditer(material):
        plain.append(normalize(material[start:match.start()]))
        for passage in _passages(match[0]):
            if passage:
                tables.append(normalize(passage))
        start = match.end()
    plain.append(normalize(material[start:]))
    # 分隔符禁止跨不相关片段匹配。去空白不删除标点、运算符或数字。
    exact = '\0'.join(plain + tables)
    compact = ''.join('\0'.join(tables).split())

    def matches(source):
        quote = normalize(source)
        if '\0' in quote or len(quote) < 5:
            return False
        if quote in exact:
            return True
        tight = ''.join(normalize(unescape(source)).split())
        return '\0' not in tight and len(tight) >= 5 and tight in compact

    return matches
