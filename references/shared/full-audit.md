# Full audit

`wp-full-audit` runs the pack's read-only checks and writes one report. The report is the handoff to Claude or Cursor: a markdown file for a person, and a JSON queue an agent can keep executing. `scripts/full_audit.py` is the classifier. Trust its `gate` field.

The audit never writes to the site. Applying a fix is a later step, through `shared/safety.md` and `scripts/safe_write.py`.

## Modes

| Mode | Also called | What the agent does after the report |
|---|---|---|
| `blitz` | wild, auto | After one backup or staging confirmation, apply every `auto` item in capped batches. Draft `confirm` items and wait with that next batch. `human` items wait for a decision. |
| `guided` | | Draft every `confirm` item, including titles, descriptions, and passages. Apply one approved batch at a time. `human` items are not drafted. |
| `review` | default | List mechanical fixes for approval. Leave copy, schema ownership, crawler policy, and indexation judgments until the user picks rows. |
| `strict` | manual | Stop after the report. Every item has evidence, the owner, and a question. No wording is drafted and no change file is built. |

## Classes and gates

Each finding has a class. The mode turns that class into a gate.

| Class | Meaning | blitz | guided | review | strict |
|---|---|---|---|---|---|
| mechanical | The measured value determines the fix. No new facts, and no module is turned off. Canonicals that are missing or point at a dead URL, internal links that already redirect, a missing Sitemap line, indexable internal search, indexable attachment pages, indexable cart, checkout, and account URLs. | `auto` | `confirm` | `confirm` | `human` |
| judgment | The fix is wording drafted from text already on the site: titles, descriptions, headings, citability rewrites. | `confirm` | `confirm` | `human` | `human` |
| decision | A person chooses: conflicts, which schema owner wins, crawler policy, money-page noindex, alt text, missing facts, turning a theme or plugin feature off. | `human` | `human` | `human` | `human` |
| handoff | The owner is the server, the host, or a firewall. | `handoff` | `handoff` | `handoff` | `handoff` |
| note | Informational. Severity `info`, or a conflict that does not block writes. | `note` | `note` | `note` | `note` |

An unrecognised code is judgment, so it can never land in `auto`.

`auto` drops to `human` when the fingerprint's `writes` map blocks that item's area. On URL-only access `auto` drops to `confirm` and `apply` is `none`, because there is no WP-CLI write path.

## What blitz will not apply

- Turning off an SEO-suite module, WooCommerce structured data, or a theme feature.
- Titles, descriptions, alt text, or passage rewrites.
- Divi, Bricks, or Flatsome content. Those items stay `dry-run-only`.
- Price, stock, SKU, identifiers, variations, or orders.
- A second batch of the same settings area. robots.txt and llms.txt stay one change set.
- Anything whose facts are not already on the site.

## Report files

Written under `.wp-seo-geo/` (or `WP_SEO_GEO_DIR`):

- `full-audit-<host>-<YYYYMMDD-HHMM>.json` — the queue
- `full-audit-<host>-<YYYYMMDD-HHMM>.md` — the report a person reads

JSON fields the next turn needs: `mode`, `stack_line`, `access`, `wp`, `writes`, `geo`, `conflicts`, `queue`, `not_checked`, `agent`.

Each queue item: `id`, `gate`, `class`, `severity`, `code`, `title`, `urls`, `url_count`, `evidence`, `owner`, `fix`, `skill`, `question`, `draft`, `apply` (`safe_write`, `dry-run-only`, or `none`), `source`.

`agent.instructions` restates the mode so a fresh session can continue without re-reading this file. `agent.caps` repeats the batch caps from `shared/safety.md`.

## Running it

```bash
S=scripts   # or ../wp-detect/scripts from another skill
python3 $S/full_audit.py https://example.com --mode review
python3 $S/full_audit.py https://example.com --wp "wp --path=/srv/site" --mode blitz
python3 $S/full_audit.py https://example.com --mode guided --gsc pages.csv --keywords keywords.csv
python3 $S/full_audit.py --self-test
```

Optional inputs, omitted from the run when absent: `--gsc` (Search Console export), `--keywords`, `--measurement` (a `geo_panel.py` file). Missing inputs are "not measured".

## MCP

`scripts/mcp_server.py` is a stdio MCP server with one tool, `wp_seo_geo_audit`. It runs this audit and returns the summary, the queue counts, and the two file paths. The full queue stays in the JSON file. Arguments: `url`, `mode` (`blitz`, `guided`, `review`, `strict`), optional `wp`, `limit`, `keywords`, `gsc`, `measurement`. A WP-CLI prefix can also be set as `WP_CLI` in the server environment. Passwords stay in `WP_USER` and `WP_APP_PASSWORD`.

```json
{
  "mcpServers": {
    "wp-seo-geo": {
      "command": "python3",
      "args": ["scripts/mcp_server.py"],
      "cwd": "/absolute/path/to/this/repo"
    }
  }
}
```

Cursor and Claude Desktop both use this shape. The tool call can take several minutes on a large site. Lower `--limit` through the tool's `limit` argument when the client times out.
