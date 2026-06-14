# dailin-blog-tool

Query and explore your Obsidian → Quartz blog content via CLI, HTTP API, or Claude Code skill.

## Components

### 1. Quartz Emitter (`quartz-emitter/dataExport.ts`)

Adds a `DataExport` plugin to your Quartz build pipeline. On each `npx quartz build`, it generates:

- `public/data/articles.json` — all published articles with title, slug, tags, date, description
- `public/data/content/<slug>.md` — full article content as markdown

**Usage**: Copy to `quartz/plugins/emitters/`, add `Plugin.DataExport()` to emitters list in `quartz.config.ts`.

### 2. CLI + HTTP Server (`dailin.py`)

```bash
python3 dailin.py recent -n 5              # Recent articles
python3 dailin.py tag ai                    # Articles by tag (hierarchical)
python3 dailin.py tags                      # All tags with counts
python3 dailin.py get "Obsidian笔记流"       # Full article content
python3 dailin.py search "deepseek"         # Search by title/description
python3 dailin.py serve --port 8766         # HTTP API server
```

The HTTP server provides:
| Endpoint | Description |
|----------|-------------|
| `GET /api/articles` | All articles |
| `GET /api/articles?tag=ai` | Filter by tag |
| `GET /api/articles/recent?n=5` | Recent articles |
| `GET /api/tags` | All tags with counts |
| `GET /api/article/<slug>` | Article content (markdown) |
| `GET /api/search?q=<query>` | Full-text search |
| `GET /api/ping` | Health check |

Default data path: `~/quartz/public/data/` (override with `--data-dir` or `DAILIN_DATA_DIR` env var).

### 3. Claude Code Skill (`SKILL.md`)

Registers the tool as a Claude Code skill so you can ask questions like:
- "What have I written recently?"
- "Find articles about AI"
- "Show me the content of my Obsidian note"
- "What tags does my blog have?"

Place `SKILL.md` and `dailin.py` in `.claude/skills/dailin/` inside your Obsidian vault. Claude Code automatically picks up the skill when you ask blog-related questions.

## Quick Start

1. Add `DataExport` emitter to Quartz and run `npx quartz build`
2. Use `dailin.py` to query the generated data
3. (Optional) Install as a Claude Code skill for natural language queries

## Requirements

- Python 3 (stdlib only, no dependencies)
- Quartz 4.x (for the emitter)
