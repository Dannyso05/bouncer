"""Bouncer as an MCP server (stdio), so any MCP client can call it as a tool.

    claude mcp add bouncer -- uvx --from git+https://github.com/JustinYu092/bouncer --with mcp bouncer-mcp

Runs locally; page content never leaves the machine.
"""

from __future__ import annotations

from pathlib import Path

from .core import check
from .rules import load_rules

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    try:
        from mcp.server.fastmcp import FastMCP as _Server
    except ImportError as e:  # pragma: no cover
        raise SystemExit(
            "bouncer-mcp needs the MCP SDK: pip install 'mcp' (or run it with uvx --with mcp)"
        ) from e

INSTRUCTIONS = (
    "Bouncer tells you whether fetched web content is real or junk (Cloudflare/anti-bot challenge, "
    "CAPTCHA, login wall, paywall, cookie wall, soft 404, empty JS shell, rate limit). Call check_content "
    "on any scraped page before reading or summarizing it, and pass the url and status code when you "
    "have them. If ok is false, don't use the content and don't retry the same request; try another source."
)

server = _Server("bouncer", instructions=INSTRUCTIONS)


def _verdict(v) -> dict:
    return {
        "ok": v.ok,
        "flagged": v.flagged,
        "category": v.category,
        "reason": v.reason,
        "confidence": round(v.confidence, 2),
        "rule_id": v.rule_id,
    }


@server.tool()
def check_content(
    content: str, url: str | None = None, status_code: int | None = None, mode: str = "block"
) -> dict:
    """Check fetched web content (HTML, markdown or text). Returns ok=false for junk pages,
    with the category (blocked, captcha, login_wall, paywall, consent, js_shell, not_found,
    rate_limited, http_error, empty) and the reason. mode="warn" reports without blocking."""
    return _verdict(check(content, url=url, status_code=status_code, mode=mode, source="mcp"))


@server.tool()
def check_file(path: str, url: str | None = None, status_code: int | None = None) -> dict:
    """Check a saved page on this machine (an .html, .md or .txt file) the same way as check_content."""
    p = Path(path).expanduser()
    if not p.is_file():
        return {"error": f"no such file: {p}"}
    return _verdict(
        check(
            p.read_text(encoding="utf-8", errors="replace"),
            url=url,
            status_code=status_code,
            source="mcp",
        )
    )


@server.tool()
def list_rules() -> list:
    """List Bouncer's built-in rules: id, category and description."""
    return [
        {"id": r.id, "category": r.category, "description": r.description} for r in load_rules()
    ]


def main() -> None:
    server.run("stdio")


if __name__ == "__main__":
    main()
