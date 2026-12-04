"""Bouncer: stop junk web responses before they reach your LLM."""

from .core import check
from .log import configure
from .rules import Rule, RuleError, load_rules, parse_rule
from .verdict import CATEGORIES, Finding, Verdict
from .adapters.guard import guard

__all__ = [
    "check",
    "configure",
    "guard",
    "load_rules",
    "parse_rule",
    "Rule",
    "RuleError",
    "Verdict",
    "Finding",
    "CATEGORIES",
]
__version__ = "0.1.0"
