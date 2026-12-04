# Changelog

## [0.1.0] - 2026-12-04

First release.

- `check()` with status-code, YAML-rule, app-shell and empty-page detectors; 17 built-in rules
- `@guard` decorator, Firecrawl and Tavily adapters, `bouncer report` cost summary
- Hidden elements (`display:none`, `hidden`) no longer count as visible text
- Benchmarks: hand-labeled corpus, real pages from other open-source projects (22/22 block pages caught, 0/131 real pages blocked), and a random CrUX URL sample for `run_urls.py`
- Claude plugin with two skills
