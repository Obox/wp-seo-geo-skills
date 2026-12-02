---
name: wp-full-audit
description: >
  Runs the whole WordPress SEO and GEO pack and writes one report an agent can keep executing.
  Covers stack detection, technical SEO, titles and meta, schema, sitemaps and robots, internal links,
  the WooCommerce catalog when a shop is active, AI crawlers, llms.txt, citability, and the GEO score.
  Four modes: blitz (wild; applies only reversible mechanical fixes after one backup confirmation),
  guided (drafts fixes and approves one batch at a time), review (default; lists fixes and waits),
  and strict (evidence and a question on every item; a person decides before any draft).
  Use for "full SEO audit", "SEO and GEO report", "kick the site into gear", "audit everything",
  or when the user names a mode (blitz, wild, guided, review, strict). One URL uses wp-seo-page.
license: MIT
---

# wp-full-audit

One read-only pass over the pack, then a single report. The markdown file is for a person. The JSON queue is for the next turn in Claude or Cursor. Classification lives in `../wp-detect/references/shared/full-audit.md` and is applied by `full_audit.py`. Trust the `gate` on each item.

Reference files named below live in `../wp-detect/references/`. Scripts live in `../wp-detect/scripts/` (`S=../wp-detect/scripts`). Python 3 standard library only.

## 1. Pick the mode

| The user says | Mode |
|---|---|
| wild, blitz, go all out, fix everything you safely can | `blitz` |
| guided, work through it with me, one batch at a time | `guided` |
| nothing, review, a report I can act on | `review` |
| strict, manual, ask me before anything | `strict` |

Say which mode you are using in the first line of the reply. `review` is the default when they did not pick one.

## 2. Run

```bash
S=../wp-detect/scripts
python3 $S/full_audit.py https://example.com --mode review
python3 $S/full_audit.py https://example.com --wp "wp --path=/srv/site" --mode blitz
python3 $S/full_audit.py https://example.com --mode guided --gsc pages.csv --keywords keywords.csv --measurement .wp-seo-geo/panel.json
```

Drop `--wp` for a URL-only run. Add `--limit` on a large site or a slow host. The crawl limit defaults to 300 (blitz), 200 (guided), 150 (review), or 80 (strict).

The script writes:

- `.wp-seo-geo/full-audit-<host>-<time>.md`
- `.wp-seo-geo/full-audit-<host>-<time>.json`

Read the markdown back and lead the reply with its summary. Do not paste the whole queue when it is long; name the file and the first items in each gate.

An MCP client can call the tool `wp_seo_geo_audit` on `scripts/mcp_server.py` instead of this shell command. Same report, same gates. When the tool result is already in the conversation, read the saved files and continue at step 3. Do not crawl the site again.

## 3. Continue in the mode

Follow `agent.instructions` in the JSON. The audit itself has written nothing.

**blitz.** Ask once for a backup, snapshot, or staging or local copy if the user has not already named one. Then apply items whose `gate` is `auto` and whose `apply` is `safe_write`, through `safe_write.py`, in batches inside `agent.caps`. Dry-run, then apply with `--confirm` set to their sentence. Stop on the first error, read back, and print the rollback note. `dry-run-only` items (Divi, Bricks, Flatsome) are shown and left for a person. Draft `confirm` items from text already on the site and stop with that batch. Leave `human` items as questions.

**guided.** Draft every `confirm` item. Show one batch. Apply it only after the user approves that batch and has named a backup or staging copy. Then take the next batch. `human` items stay as questions.

**review.** Deliver the report. Build a dry-run for `confirm` items only when the user asks to continue, and only for the ids they name.

**strict.** Stop. Each item already has evidence, the owner, the skill, and the question. The next step starts when the user answers one id.

## Gates

| Gate | Meaning |
|---|---|
| `auto` | Mechanical and reversible. blitz may apply it after the one confirmation. |
| `confirm` | Needs an approval, and in blitz or guided a draft when the class is judgment. |
| `human` | A person decides before any draft: conflicts, schema ownership, crawler policy, alt text, missing facts, turning a feature off. |
| `handoff` | Server, host, or firewall. The pack does not change it. |
| `note` | Informational. |

`auto` never includes titles, descriptions, alt text, passage rewrites, or turning a module off. An unknown finding code cannot become `auto`.

## Rules

- Read-only until step 3, and step 3 still uses `shared/safety.md`. One backup sentence, a dry-run, batch caps, stop on the first error, read back, rollback note.
- Missing data stays "not measured". The Not checked list is part of the report.
- One SEO suite owns titles, canonicals, robots, and schema. One system owns Product schema. Conflicts are in the report; do not clear them by disabling a module unless the user answered that item.
- Do not add facts, statistics, or sources that are not already on the site or supplied by the user.
- URL-only runs have `apply: none`. Say that WP-CLI is required before any write.
- Credentials stay in `WP_USER` and `WP_APP_PASSWORD`. Do not put them in the report or the MCP arguments.

## License

MIT. Original orchestration. The checks it runs keep the licenses of their own skills.
