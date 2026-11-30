# -*- coding: utf-8 -*-
"""验证码识别的单元测试。

app/parser.py 里的识别规则是纯函数，适合直接测。
跑法：python -m pytest -q
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.parser import extract_code, html_to_text  # noqa: E402


class TestKeywordCode:
    """关键词后面跟数字 —— 最可靠的那种"""

    def test_cn_验证码(self):
        r = extract_code("", "你的验证码是 123456，请尽快使用")
        assert r["code"] == "123456"

    def test_cn_校验码(self):
        r = extract_code("", "校验码：8842")
        assert r["code"] == "8842"

    def test_cn_动态密码(self):
        r = extract_code("", "动态密码 654321")
        assert r["code"] == "654321"

    def test_en_verification_code(self):
        r = extract_code("", "Your verification code is 123456")
        assert r["code"] == "123456"

    def test_en_one_time_password(self):
        r = extract_code("", "One-time password: 445566")
        assert r["code"] == "445566"

    def test_en_sign_in_code(self):
        r = extract_code("", "Use sign-in code 112233 to sign in")
        assert r["code"] == "112233"

    def test_code_in_subject(self):
        r = extract_code("你的登录验证码 334455", "这封邮件正文里没有验证码")
        assert r["code"] == "334455"

    def test_code_8digit(self):
        r = extract_code("", "验证码：12345678")
        assert r["code"] == "12345678"

    def test_code_7digit(self):
        r = extract_code("", "验证码：1234567")
        assert r["code"] == "1234567"

    def test_code_4digit(self):
        r = extract_code("", "验证码：1234")
        assert r["code"] == "1234"


class TestSplitCode:
    """123-456 / 123 456 这种被隔开的写法"""

    def test_split_with_dash(self):
        r = extract_code("", "你的验证码是 123-456，请勿泄露")
        assert r["code"] == "123456"

    def test_split_with_space(self):
        r = extract_code("", "验证码 123 456")
        assert r["code"] == "123456"


class TestExclusions:
    """不该当成验证码的东西"""

    def test_url_with_code_param(self):
        # 备案号里的数字不能被当成验证码
        body = "详见 https://beian.miit.gov.cn/icp?code=11010502033296 了解详情"
        r = extract_code("", body)
        assert r["code"] is None

    def test_year_not_code(self):
        r = extract_code("", "验证码：2024")
        assert r["code"] is None

    def test_repeated_digits_rejected(self):
        r = extract_code("", "验证码：111111")
        assert r["code"] is None

    def test_no_context_no_code(self):
        # 一封普通邮件里的长数字不该被识别
        r = extract_code("您的订单", "订单号 1234567890123 已发货")
        assert r["code"] is None

    def test_phone_number_not_code(self):
        r = extract_code("", "如有问题请拨打 400-123-4567")
        assert r["code"] is None


class TestStandaloneFallback:
    """没有关键词，但附近有「登录/验证」这类词时的兜底"""

    def test_standalone_6digit_near_context(self):
        r = extract_code("", "请在登录页面输入 246810 完成验证")
        assert r["code"] == "246810"

    def test_standalone_without_context(self):
        r = extract_code("", "数字是 135790")
        assert r["code"] is None


class TestHtmlToText:
    def test_strip_tags(self):
        html = "<html><body><p>验证码：<b>123456</b></p></body></html>"
        assert "123456" in html_to_text(html)

    def test_script_removed(self):
        html = "<script>var x = 999999;</script><p>你好</p>"
        assert "999999" not in html_to_text(html)

    def test_br_becomes_newline(self):
        assert "\n" in html_to_text("第一行<br>第二行")

    def test_entities(self):
        assert "&" in html_to_text("A&amp;B")

    def test_empty(self):
        assert html_to_text("") == ""
        assert html_to_text(None) == ""


class TestEdgeCases:
    def test_empty_input(self):
        r = extract_code("", "")
        assert r["code"] is None
        assert r["confidence"] == 0.0

    def test_none_subject(self):
        r = extract_code(None, "验证码：123456")
        assert r["code"] == "123456"

    def test_confidence_high_for_keyword(self):
        r = extract_code("", "验证码：123456")
        assert r["confidence"] >= 0.9

    def test_result_has_how(self):
        r = extract_code("", "验证码：123456")
        assert r["how"]
