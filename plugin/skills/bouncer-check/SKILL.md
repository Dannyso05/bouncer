---
name: bouncer-check
description: This skill should be used when the user asks "is this page junk", "check this scraped page", "did the scraper get blocked", "run bouncer on this", or shares a saved HTML or markdown response and wants to know whether it is a real page or a block page, CAPTCHA, login wall or empty response.
metadata:
  version: "0.1.0"
---

# Check a saved web response with Bouncer

Tell the user whether a fetched page is real content or junk, and why.

## Steps

1. Get the content to check. Accept a file path, a folder of saved responses, or text the user pasted (write pasted text to a temporary file). Also ask for, or read from context, the URL and HTTP status code if the user has them: site rules need the URL, and the status code is the cheapest signal. Don't ask if they don't have them.
2. Find a way to run Bouncer, in this order:
   - The bouncer MCP tools (`check_content`, `check_file`) are available: call them directly and skip step 3.
   - `bouncer` already on PATH: use it.
   - `uv` available: `uvx --from git+https://github.com/JustinYu092/bouncer bouncer ...` (nothing gets installed permanently).
   - Otherwise ask the user before installing: `pip install git+https://github.com/JustinYu092/bouncer`.
3. Run: `bouncer check <file> --url <url> --status <code>` (omit the flags you don't have). Exit code 0 means the page passes; 1 means Bouncer would withhold it. The printed line has the category, confidence and reason.
4. For a folder, check every file and give one summary line per category, then list the files that were withheld.
5. Explain the result in one or two plain sentences: what kind of page it is (for example "a Cloudflare challenge page, not the article") and what to do next (retry later, use a different source, or treat as missing). Don't paste the page back.

## When Bouncer looks wrong

If the verdict looks wrong (junk passed, or a real page withheld), say so and offer to fix it with the bouncer-web-guard skill, which covers writing and testing a new rule.
