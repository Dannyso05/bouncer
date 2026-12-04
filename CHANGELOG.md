# Changelog

## [Unreleased]

- `@guard` awaits async tools and checks the value they return. `@guard` and `@guard(...)` both work, and the wrapped signature is preserved.
- `@guard` checks Firecrawl-style documents and search-hit lists. Other non-string results still pass through. `content_getter=` extracts text from a custom shape (`None` skips the check).
- URL detection also looks past the first positional argument and at other keyword arguments.
- The secret history scan reads branches, tags, and remotes. It skips the synthetic merge commit a pull request build checks out, whose author is the account profile address and which is not on a branch.

## [0.2.0] - 2026-12-04

- MCP server (`bouncer-mcp`): `check_content`, `check_file`, `list_rules`; one-line setup with `claude mcp add`
- Claude plugin now starts the MCP server too; skills install with `npx skills add JustinYu092/bouncer`
- Benchmark runner: rejects garbled API keys, never logs the key, saves `summary.txt`; Windows one-click script
- README "Get started" section

## [0.1.0] - 2026-12-04

First release.

- `check()` with status-code, YAML-rule, app-shell and empty-page detectors; 17 built-in rules
- `@guard` decorator, Firecrawl and Tavily adapters, `bouncer report` cost summary
- Hidden elements (`display:none`, `hidden`) no longer count as visible text
- Benchmarks: hand-labeled corpus, real pages from other open-source projects (22/22 block pages caught, 0/131 real pages blocked), and a random CrUX URL sample for `run_urls.py`
- Claude plugin with two skills
