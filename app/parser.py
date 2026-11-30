# -*- coding: utf-8 -*-
"""验证码提取：从邮件标题 + 正文里找出验证码数字。

思路：
1. 先把 HTML 正文转成纯文本；
2. 优先找「验证码/verification code」这类关键词后面紧跟的数字（最可靠）；
3. 找不到关键词时，退而求其次找独立存在的 6/8 位数字（被字母或数字夹住的排除）；
4. 排除年份、电话号等干扰项。
"""

import re

# 中文关键词
CN_WORDS = [
    "验证码", "校验码", "动态码", "动态密码", "确认码", "安全码",
    "激活码", "登录码", "短信验证码", "一次性密码", "身份验证码",
]

# 英文关键词（按长度从长到短匹配，避免 "code" 抢先匹配到 "verification code" 里）
EN_WORDS = [
    "verification code", "verify code", "security code", "authentication code",
    "one-time password", "one time password", "one-time passcode",
    "login code", "sign-in code", "confirmation code", "access code",
    "passcode", "otp", "pin code", "code",
]

_KEYWORD_RE = re.compile(
    "|".join(re.escape(w) for w in sorted(CN_WORDS + EN_WORDS, key=len, reverse=True)),
    re.IGNORECASE,
)

# 关键词之后、最多 30 个非数字字符内出现的数字串
_AFTER_KEYWORD_RE = re.compile(
    r"(?:%s)[^0-9]{0,30}(\d{3,8})(?!\d)" % "|".join(
        re.escape(w) for w in sorted(CN_WORDS + EN_WORDS, key=len, reverse=True)
    ),
    re.IGNORECASE,
)

# 网址整段剔掉：备案号、短链里的 "code=123456" 不算验证码
_URL_RE = re.compile(r"(?:https?://|www\.)[^\s\"'<>）)】]+", re.IGNORECASE)

# 被空格或短横线隔开的六位码，例如 "123 456" / "123-456"
_SPLIT_CODE_RE = re.compile(r"(?<![\dA-Za-z])(\d{3})[ \-](\d{3})(?![\dA-Za-z])")

# 独立数字（前后都不是字母或数字）
_STANDALONE_RE = re.compile(r"(?<![\dA-Za-z])(\d{4,8})(?![\dA-Za-z])")

_YEAR_RE = re.compile(r"^(19|20)\d{2}$")

# 「这封邮件像不像在发验证码」——避免把订单号、快递号当成验证码弹出来
_CONTEXT_RE = re.compile(
    r"验证|认证|校验|登录|登入|动态密码|一次性|安全代码"
    r"|verif|sign[- ]?in|log[- ]?in|authenticat|otp|passcode|security code|one[- ]time",
    re.IGNORECASE,
)


def html_to_text(html: str) -> str:
    """把 HTML 粗暴地转成纯文本（够用即可，不引第三方库）。"""
    if not html:
        return ""
    s = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    s = re.sub(r"(?i)<br\s*/?>", "\n", s)
    s = re.sub(r"(?i)</(p|div|tr|td|h[1-6]|li|table)>", "\n", s)
    s = re.sub(r"(?s)<[^>]+>", " ", s)
    s = (s.replace("&nbsp;", " ").replace("&amp;", "&")
           .replace("&lt;", "<").replace("&gt;", ">")
           .replace("&quot;", '"').replace("&#39;", "'").replace("&apos;", "'"))
    # 压缩空白
    s = re.sub(r"[ \t\u00a0]+", " ", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    return s.strip()


def _is_plausible(code: str, allow_four: bool) -> bool:
    """排除明显的干扰数字。"""
    if not code.isdigit():
        return False
    n = len(code)
    if n == 4 and not allow_four:
        return False
    if n == 4 and _YEAR_RE.match(code):
        return False
    # 0000 / 111111 这类明显不是验证码
    if len(set(code)) == 1:
        return False
    return True


def _near_context(text: str, start: int, end: int, window: int = 90) -> bool:
    """数字附近有没有「验证码/登录/code」这类词。
    只认附近的，避免整封邮件里随便一个数字被当成验证码。"""
    seg = text[max(0, start - window): min(len(text), end + window)]
    return bool(_CONTEXT_RE.search(seg))


def extract_code(subject: str, body: str) -> dict:
    """返回 {"code": str|None, "confidence": float, "how": str}。"""
    subject = subject or ""
    text = (subject + "\n" + body) if subject else body
    text = _URL_RE.sub(" ", text)

    # 1) 关键词 + 数字（最可靠）
    for m in _AFTER_KEYWORD_RE.finditer(text):
        cand = m.group(1).rstrip()
        # 只取 4/6/7/8 位，5 位基本是金额或编号
        if len(cand) in (4, 6, 7, 8) and _is_plausible(cand, allow_four=True):
            return {"code": cand, "confidence": 0.95, "how": "关键词后数字"}

    # 2) "123 456" / "123-456" 形式
    m = _SPLIT_CODE_RE.search(text)
    if m and _KEYWORD_RE.search(text):
        cand = m.group(1) + m.group(2)
        if _is_plausible(cand, allow_four=False):
            return {"code": cand, "confidence": 0.85, "how": "拆分数字"}

    # 以下兜底规则只对「看起来像验证邮件」的正文生效，
    # 否则订单号、运单号这类长数字会被误判
    if not _CONTEXT_RE.search(text):
        return {"code": None, "confidence": 0.0, "how": "不像验证邮件"}

    # 3) 独立 6 位数字（常见验证码长度），且附近要有「验证码/登录」这类词
    for m in _STANDALONE_RE.finditer(text):
        cand = m.group(1)
        if len(cand) == 6 and _is_plausible(cand, allow_four=False) \
                and _near_context(text, m.start(), m.end()):
            return {"code": cand, "confidence": 0.7, "how": "独立六位数字"}

    # 8 位码几乎都紧跟在关键词后面（第 1 步已经覆盖），
    # 这里不再做「独立 8 位」兜底——否则账单号、账户号会被误判。

    return {"code": None, "confidence": 0.0, "how": "未识别"}
