"""The result object returned by bouncer.check()."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple

# Every category a verdict can carry. None means the response looked fine.
CATEGORIES = (
    "http_error",    # 4xx/5xx status code
    "rate_limited",  # 429 or "too many requests" pages
    "blocked",       # anti-bot challenge, WAF block, "access denied"
    "captcha",       # a CAPTCHA the agent cannot solve
    "login_wall",    # content hidden behind sign-in
    "paywall",       # content hidden behind a subscription
    "consent",       # page is only a cookie / privacy consent wall
    "js_shell",      # empty app shell that needs JavaScript to render
    "not_found",     # soft 404: status 200 but "page not found"
    "empty",         # nothing (or almost nothing) came back
    "gone",          # the site says it closed, shut down or was seized
    "parked",        # a parked domain: ads and "related searches", no content
    "redirected",    # ended up on a different site than requested (warns by default)
)


@dataclass(frozen=True)
class Finding:
    """One detector's opinion about a response."""

    category: str
    reason: str
    confidence: float
    rule_id: Optional[str] = None


@dataclass(frozen=True)
class Verdict:
    """What bouncer decided about one response.

    ok        -- True if the content should be passed on to the LLM.
    flagged   -- True if any detector matched (in "warn" mode ok stays True).
    category  -- one of CATEGORIES, or None.
    reason    -- short human-readable explanation.
    confidence-- 0.0-1.0, how sure the matching detector is.
    rule_id   -- id of the YAML rule that matched, if any.
    findings  -- every finding, strongest first.
    """

    ok: bool
    flagged: bool = False
    category: Optional[str] = None
    reason: str = ""
    confidence: float = 0.0
    rule_id: Optional[str] = None
    findings: Tuple[Finding, ...] = field(default_factory=tuple)

    def __str__(self) -> str:
        if not self.flagged:
            return "OK"
        state = "BLOCK" if not self.ok else "WARN"
        return f"{state} {self.category} ({self.confidence:.2f}): {self.reason}"
