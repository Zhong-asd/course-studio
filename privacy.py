"""本地规则只识别常见格式。返回替换次数，不保存原文或匹配内容。"""

import hashlib
import hmac
import json
import re
import secrets
from collections import Counter


EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(
    r"(?<!\d)(?:"
    r"(?:\+?86[ -]?)?1[3-9]\d[ -]?\d{4}[ -]?\d{4}"  # 中国大陆手机
    r"|(?:\+86[ -]?0?|0)\d{2,3}[ -]?\d{7,8}"         # 带区号的固话
    r"|(?:\+?1[ .-]?)?(?:\(\d{3}\)[ ]?|\d{3}[ .-])\d{3}[ .-]\d{4}"
    r")(?!\d)"
)
# 保留标签。Markdown 粗体和中英文冒号均可，绝不跨行吞掉下一节。
SEP = r"(?:\*\*)?[ \t]*[:：](?:\*\*)?[ \t]*"
STUDENT = re.compile(
    r"(?P<label>(?:\bstudent[ \t]*(?:id|number|no\.?)|学号)" + SEP + r")"
    r"[A-Z0-9][A-Z0-9_-]{3,23}(?![A-Z0-9_-])", re.I
)
NAME = re.compile(
    r"(?P<label>(?:\b(?:instructor|professor|teacher|student|faculty)(?:[ \t]+name)?"
    r"|(?:^|[|;])[ \t#*-]*name|任课教师|授课教师|教师姓名|学生姓名|姓名)" + SEP + r")"
    r"(?![ \t]|\*\*|\[(?:NAME|EMAIL|PHONE)\])[^|;<\r\n；，]+?(?=[|;<\r\n；，]|\Z|\(?\[(?:EMAIL|PHONE)\]"
    r"|(?:e-?mail|phone|student[ \t]*id|学号|邮箱|电话)[ \t]*[:：])", re.I | re.M
)
LABELED_PHONE = re.compile(
    r"(?P<label>(?:\b(?:phone|tel\.?|mobile)|电话|手机号码|手机号)" + SEP + r")"
    r"\+?\d[\d ().-]{5,20}\d(?!\d)", re.I
)
# 大纲正文常将联系人写作 “Dr. Example Person (email)”，只处理紧邻邮箱的称谓。
CONTACT_NAME = re.compile(
    r"\b(?:Dr|Prof)\.[ \t]+[^\W\d_][\w.'’-]*(?:[ \t]+[^\W\d_][\w.'’-]*){0,3}"
    r"(?=[ \t]*\(?\[EMAIL\])", re.I
)


def redact(text: str) -> tuple[str, dict]:
    # 按规则替换常见个人信息并计数。规则可能漏检，仍需人工检查预览。
    counts = Counter()
    for pattern, kind in ((EMAIL, 'EMAIL'), (STUDENT, 'STUDENT_ID'), (LABELED_PHONE, 'PHONE'),
                          (PHONE, 'PHONE')):
        prefix = r'\g<label>' if 'label' in pattern.groupindex else ''
        text, hits = pattern.subn(prefix + f'[{kind}]', text)
        if hits:
            counts[kind] += hits

    def mask_name(match):
        value = match[0]
        return match['label'] + '[NAME]' + value[len(value.rstrip()):]

    text, hits = NAME.subn(mask_name, text)
    text, contacts = CONTACT_NAME.subn('[NAME]', text)
    if hits or contacts:
        counts['NAME'] = hits + contacts
    return text, dict(counts)


def preview(fields: dict) -> tuple[dict, dict]:
    cleaned, counts = {}, Counter()
    for key, text in fields.items():
        cleaned[key], hits = redact(text)
        counts.update(hits)
    return cleaned, dict(counts)


# 将预览凭据绑定到本次操作和实际文本。服务重启或修改任一字段后必须重新预览。
_KEY = secrets.token_bytes(32)


def preview_token(mode: str, fields: dict) -> str:
    # 将操作类型和预览文本绑定到校验值，文本变化后旧校验值失效。
    payload = json.dumps([mode, fields], sort_keys=True).encode()
    return hmac.new(_KEY, payload, hashlib.sha256).hexdigest()


def matches_preview(mode: str, fields: dict, token: str) -> bool:
    return (isinstance(token, str) and token.isascii()
            and hmac.compare_digest(preview_token(mode, fields), token))
