import json

import pytest

import bouncer
from bouncer import RuleError, check, parse_rule


def test_clean_text_passes():
    v = check(
        "A normal paragraph about gardening, soil, water and the light tomatoes need to grow well."
    )
    assert v.ok and not v.flagged and v.category is None
    assert str(v) == "OK"


def test_empty_is_blocked():
    v = check("   ")
    assert not v.ok and v.category == "empty"


def test_none_content_is_empty():
    assert check(None).category == "empty"


def test_short_text_is_reported_but_not_blocked_by_default():
    v = check("Too short.")
    assert v.flagged and v.category == "empty"
    assert v.ok  # confidence 0.6 is below the default threshold of 0.7


def test_status_codes():
    assert check("x" * 100, status_code=429).category == "rate_limited"
    assert check("x" * 100, status_code=403).category == "blocked"
    assert check("x" * 100, status_code=404).category == "not_found"
    assert check("x" * 100, status_code=503).category == "http_error"
    assert check("x" * 100, status_code=200).ok


def test_cf_mitigated_header():
    v = check("x" * 100, headers={"CF-Mitigated": "challenge"})
    assert v.category == "blocked"


def test_warn_mode_never_blocks():
    v = check("", mode="warn")
    assert v.ok and v.flagged and v.category == "empty"


def test_bad_mode():
    with pytest.raises(ValueError):
        check("x", mode="nope")


def test_specific_rule_beats_empty():
    html = '<html><body><script src="https://ct.captcha-delivery.com/c.js"></script></body></html>'
    v = check(html)
    assert v.category == "captcha" and v.rule_id == "generic/datadome"
    assert any(f.category == "empty" for f in v.findings)


def test_off_site_redirect_warns_but_does_not_block():
    from bouncer.detectors.redirect import site

    assert site("https://shop.example.co.uk/a") == "example.co.uk"
    assert site("https://www.example.com/") == "example.com"
    text = "A real store page with plenty of products and descriptions to read. " * 10
    v = check(
        text, url="https://manga.example/", final_url="https://www.bigstore.example.com/deals"
    )
    assert v.ok and v.flagged and v.category == "redirected"
    same = check(text, url="http://example.com/", final_url="https://www.example.com/home")
    assert not same.flagged


def test_cjk_access_denied():
    assert check("ERROR GREEからのｱｸｾｽでないため､ ｱｸｾｽできません｡").category == "blocked"
    assert check("접근이 거부되었습니다. 관리자에게 문의하세요.").category == "blocked"


def test_access_denied_sentence_with_a_line_break_is_blocked():
    v = check("Access to this page\nhas been denied.")
    assert not v.ok and v.category == "blocked" and v.rule_id == "generic/access-denied"


def test_kasada_style_sentence_blocks_instead_of_empty_warning():
    # No status code. Emptiness still notices the page is short, but the
    # access-denied rule is what blocks it.
    v = check("Access to this page has been denied.")
    assert not v.ok
    assert v.category == "blocked"
    assert v.rule_id == "generic/access-denied"
    assert v.confidence >= 0.7
    assert any(f.category == "empty" and f.confidence < 0.7 for f in v.findings)


@pytest.mark.parametrize(
    "text",
    [
        "Access to this website has been denied.",
        "Access to this page was denied.",
        "Access to the requested resource has been denied.",
        "You have been denied access to this page.",
        "You've been denied access.",
        "Your access to this site has been limited.",
        "You have been blocked.",
        "Your request has been blocked.",
        "This request was blocked.",
        "Pardon Our Interruption",
        "The requested URL was rejected. Please consult with your administrator.",
    ],
)
def test_short_english_bot_block_pages(text):
    v = check(text)
    assert not v.ok and v.category == "blocked" and v.rule_id == "generic/access-denied"


@pytest.mark.parametrize(
    "text",
    [
        "The motion has been denied. The court hears the revised filing on Monday morning.",
        "You have been booked on the 9:40 tour. Meet at the west gate with your ticket.",
        "Access to the reading room is open on weekdays. Bags stay at the desk.",
        "Your access code has been sent. The gallery request was approved.",
        "Too short.",
    ],
)
def test_short_legitimate_pages_are_not_blocked(text):
    assert check(text).ok


def test_long_article_quoting_block_sentence_is_not_blocked():
    text = (
        "Operators sometimes see access to this page has been denied. "
        "The notes also mention that you have been blocked and that your request has been blocked. "
    ) * 6
    v = check(text)
    assert len(text) > 300
    assert v.ok and not v.flagged


def test_hidden_elements_do_not_count_as_visible_text():
    from bouncer.text import visible_text

    html = (
        '<html><body><p>Shown</p><div style="display: none">'
        + "x" * 5000
        + '<input type="hidden" value="1"><span>still hidden</span></div>'
        "<div hidden>also hidden</div><p>Shown again</p></body></html>"
    )
    text, _ = visible_text(html)
    assert text == "Shown Shown again"


def test_long_page_mentioning_captcha_is_not_blocked():
    text = (
        "This article explains how CAPTCHA works and why sites ask you to verify you are human. "
        * 20
    )
    assert check(text).ok


def test_site_rule_only_applies_to_its_site():
    text = "Join LinkedIn to see the full profile. Already a member? Sign in."
    assert check(text, url="https://www.linkedin.com/in/x").category == "login_wall"
    assert check(text, url="https://example.com/").ok


def test_custom_rules():
    rule = parse_rule(
        {
            "id": "custom/maintenance",
            "category": "http_error",
            "max_length": 300,
            "match": {"any": [{"contains": "down for maintenance"}]},
        }
    )
    v = check("We are down for maintenance. Back soon, thanks for your patience!", rules=[rule])
    assert not v.ok and v.rule_id == "custom/maintenance"


@pytest.mark.parametrize(
    "bad",
    [
        {"id": "x", "category": "nope", "match": {"any": [{"contains": "a"}]}},
        {"id": "x", "category": "blocked", "match": {}},
        {"id": "x", "category": "blocked", "match": {"any": [{"regex": "("}]}},
        {"id": "x", "category": "blocked", "match": {"any": [{"startswith": "a"}]}},
        {"category": "blocked", "match": {"any": [{"contains": "a"}]}},
    ],
)
def test_invalid_rules_raise(bad):
    with pytest.raises(RuleError):
        parse_rule(bad)


def test_builtin_rules_load_and_have_unique_ids():
    rules = bouncer.load_rules()
    assert len(rules) >= 10
    assert len({r.id for r in rules}) == len(rules)
    # site-specific rules are tried first
    first_generic = next(i for i, r in enumerate(rules) if not r.site_specific)
    assert all(not r.site_specific for r in rules[first_generic:])


def test_logging_writes_metadata_only(tmp_path):
    log = tmp_path / "b.jsonl"
    bouncer.configure(str(log))
    try:
        check("secret page body " * 10, url="https://example.com/a", source="test")
        check("", url="https://example.com/b", source="test")
    finally:
        bouncer.configure(None)
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert len(rows) == 2
    assert rows[1]["category"] == "empty" and rows[1]["domain"] == "example.com"
    assert "secret" not in log.read_text()
