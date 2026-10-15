# Attribution

This pack adapts workflows from three open-source repositories. Their licenses
were checked on 2026-10-15 against the commits listed below. Re-check them
before each release, because upstream repositories can change license.

| Upstream | Commit audited | License | Copyright | License text |
|---|---|---|---|---|
| [zubair-trabzada/geo-seo-claude](https://github.com/zubair-trabzada/geo-seo-claude) | `989cae01e8ebbc42a9ec798eb9e7cb423f5ec89c` (2026-10-05) | MIT | Copyright (c) 2026 Zubair Trabzada | [`LICENSES/MIT-geo-seo-claude.txt`](LICENSES/MIT-geo-seo-claude.txt) |
| [nowork-studio/notfair-plugin](https://github.com/nowork-studio/notfair-plugin) | `9afd332f421d58498ddac4fc3b41bbcd66ebe513` (2026-10-14) | MIT | Copyright (c) 2026 Toprank Contributors | [`LICENSES/MIT-notfair-plugin.txt`](LICENSES/MIT-notfair-plugin.txt) |
| [aaron-he-zhu/aaron-marketing-skills](https://github.com/aaron-he-zhu/aaron-marketing-skills), `seo-geo/` discipline only | `d86ad032ecc013da5b82f66af39d8371b3068c10` (2026-10-15) | Apache-2.0 | Copyright 2024 Aaron He Zhu | [`LICENSES/Apache-2.0-aaron-marketing-skills.txt`](LICENSES/Apache-2.0-aaron-marketing-skills.txt) |

None of the three repositories ships a `NOTICE` file, so there is no NOTICE
content to carry forward under Apache-2.0 section 4(d).

## How the licenses combine

- The pack's own license is MIT ([`LICENSE`](LICENSE)). MIT material from
  geo-seo-claude and notfair-plugin can be redistributed under MIT as long as
  the copyright notices above stay with it.
- Apache-2.0 material cannot be relicensed as MIT. Any file in this pack that
  includes or adapts text from aaron-marketing-skills is distributed under
  Apache-2.0. Such a file:
  - sets `license: Apache-2.0` in its front matter;
  - carries a "Derived from" notice naming the upstream file and stating the
    changes made, as required by Apache-2.0 section 4(b).
- MIT text can be included inside an Apache-2.0 file, so a skill that merges
  MIT and Apache-2.0 sources is distributed as Apache-2.0.
- Nothing in this pack uses the upstream trademarks or product names to endorse
  the pack.

## What was not copied

- The paid-community promotion in the geo-seo-claude README (Skool "AI Workshop
  Community") and any agency-pricing or monetization copy.
- notfair-plugin's hosted NotFair MCP connector, its `wordpress` skill (which
  only operates through that connector), and every paid-ads, Google Ads, Meta
  Ads, GoHighLevel, and upgrade skill.
- geo-seo-claude's CRM dashboard, client proposal, prospecting, PDF report,
  and white-label tooling.
- aaron-marketing-skills disciplines other than `seo-geo`, and its
  `memory`, `hooks`, and marketplace packaging.

## Per-file provenance

[`docs/skill-inventory.md`](docs/skill-inventory.md) records the decision
(keep, merge, rewrite for WordPress, or drop) for every upstream SEO and GEO
skill. The table below lists every file in this pack that contains adapted
upstream material, and its resulting license.

| Pack file | Adapted from | License | Changes |
|---|---|---|---|
| _Filled in as each skill is ported; see the section below._ | | | |

<!-- provenance-table -->
