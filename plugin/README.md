# Bouncer plugin for Claude

Two skills that put [Bouncer](https://github.com/JustinYu092/bouncer) to work:

- **bouncer-web-guard**: adds Bouncer to an AI agent's code (warn mode first, then block), and writes and tests a new rule when Bouncer gets a page wrong.
- **bouncer-check**: checks a saved page or a folder of scraped responses and tells you, in plain words, whether each one is real content or a block page, CAPTCHA, login wall or empty response.

## Install

Claude Code:

```
/plugin marketplace add JustinYu092/bouncer
/plugin install bouncer@bouncer
```

Claude desktop app: build the plugin file and open it:

```
cd plugin && zip -r ../bouncer.plugin . -x '*.DS_Store'
```

## Try it

- "Is this scraped page real or a block page?" (attach the file)
- "Add Bouncer to the fetch tool in my agent."
- "Bouncer let this CAPTCHA page through, write a rule for it."

The plugin also starts Bouncer's MCP server (tools `check_content`, `check_file`, `list_rules`) through `uvx`, so [uv](https://docs.astral.sh/uv/) must be installed. Checking pages runs locally on your machine. If it isn't installed, Claude uses `uvx` when available, and otherwise asks before installing it with pip.
