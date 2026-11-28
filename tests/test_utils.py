import re
from datetime import datetime, timezone

import pytest

from utils.text import h, hc
from utils.security import validate_new_pin
from services.reminder_service.utils import next_occurrence, add_months
from services.finance_service.handlers.transaction_handlers import QUICK_MONEY_RE
from services.currency_service.handlers.currency_handlers import QUICK_CURRENCY_RE


def U(*a):
    return datetime(*a, tzinfo=timezone.utc)


def test_html_escape():
    assert h("<b>&</b>") == "&lt;b&gt;&amp;&lt;/b&gt;"
    assert h(None) == ""
    out = hc("<" * 50, 10)
    assert "&lt" in out and not out.endswith("&")


@pytest.mark.parametrize("pin,ok", [
    ("1234", False), ("0000", False), ("123", False), ("7391", True), ("a7b9x2", True), ("x" * 21, False),
])
def test_validate_new_pin(pin, ok):
    assert (validate_new_pin(pin) is None) is ok


def test_next_occurrence_none():
    assert next_occurrence(U(2026, 1, 1), "none", U(2026, 1, 2)) is None


def test_next_occurrence_daily_no_catchup_spam():
    nxt = next_occurrence(U(2026, 1, 1, 9), "daily", U(2026, 1, 10, 12))
    assert nxt == U(2026, 1, 11, 9)


def test_next_occurrence_weekly():
    assert next_occurrence(U(2026, 1, 1, 9), "weekly", U(2026, 1, 1, 9, 1)) == U(2026, 1, 8, 9)


def test_add_months_end_of_month():
    assert add_months(U(2026, 1, 31), 1) == U(2026, 2, 28)
    assert add_months(U(2026, 12, 15), 1) == U(2027, 1, 15)


@pytest.mark.parametrize("text,match", [
    ("35000 tushlik", True), ("50k taksi", True), ("+2 mln oylik", True), ("100", True),
    ("100 usd", False), ("100$", False), ("50 eur", False), ("salom", False),
])
def test_quick_money_regex(text, match):
    assert bool(re.match(QUICK_MONEY_RE, text, re.IGNORECASE)) is match


@pytest.mark.parametrize("text,match", [
    ("100 usd", True), ("100$", True), ("1,000.50 eur", True), ("50 rubl", True),
    ("100 so'm", False), ("100 usd tushlik", False), ("abc usd", False),
])
def test_quick_currency_regex(text, match):
    assert bool(re.match(QUICK_CURRENCY_RE, text, re.IGNORECASE)) is match


def test_reminder_worker_text_is_escaped_and_fits_caption():
    from core.tasks.reminder_worker import _build_text
    from core.database.models import Reminder
    from utils.text import MAX_CAPTION_LEN
    r = Reminder(id=1, user_id=1, text="<script>" * 500, remind_at=U(2026, 1, 1, 9), repeat_type="none")
    out = _build_text(r, MAX_CAPTION_LEN)
    assert "<script>" not in out
    # Telegram limitni entity'lar tahlil qilingandan keyingi (ko'rinadigan) matn bo'yicha sanaydi
    import html as _html
    visible = _html.unescape(re.sub(r"</?b>", "", out))
    assert len(visible) <= MAX_CAPTION_LEN
