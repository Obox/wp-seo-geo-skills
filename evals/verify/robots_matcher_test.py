#!/usr/bin/env python3
"""Unit check for ai_crawlers.py: RFC 9309 matching (longest match, Allow on ties, $ and * patterns, group
selection) and the policy draft (named groups replaced, inheritance of User-agent: * kept, Sitemap lines kept).

  python3 evals/verify/robots_matcher_test.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from ai_crawlers import parse_robots, group_for, allowed, propose
body = """User-agent: *
Disallow: /wp-admin/
Allow: /wp-admin/admin-ajax.php

User-agent: GPTBot
User-agent: CCBot
Disallow: /

User-agent: PerplexityBot
Disallow: /private/
Allow: /private/ok$

Sitemap: https://x.test/sitemap.xml
"""
g = parse_robots(body)
def acc(tok, path):
    return allowed(group_for(g, tok)[1], path)
checks = [
  ("GPTBot", "/", False), ("CCBot", "/a", False), ("ClaudeBot", "/", True), ("ClaudeBot", "/wp-admin/x", False),
  ("ClaudeBot", "/wp-admin/admin-ajax.php", True), ("PerplexityBot", "/private/x", False), ("PerplexityBot", "/private/ok", True),
  ("PerplexityBot", "/private/ok2", False), ("PerplexityBot", "/wp-admin/", True),
]
bad = [(t, p, e) for t, p, e in checks if acc(t, p) != e]
print("matcher:", "ok" if not bad else bad)
text, section, manual = propose(body, "search")
print("manual groups (multi-agent):", manual)
g2 = parse_robots(text)
print("CCBot still blocked:", not allowed(group_for(g2, "CCBot")[1], "/"), "| OAI-SearchBot inherits *:", group_for(g2, "OAI-SearchBot")[0])
star_block = "User-agent: *\nDisallow: /\n"
t3, s3, _ = propose(star_block, "search")
g3 = parse_robots(t3)
print("star-blocked -> OAI-SearchBot allowed:", allowed(group_for(g3, "OAI-SearchBot")[1], "/"), "| GPTBot blocked:", not allowed(group_for(g3, "GPTBot")[1], "/"))
print("sitemap kept:", "Sitemap:" in text)

ok = not bad and not manual and "Sitemap:" in text and allowed(group_for(g3, "OAI-SearchBot")[1], "/") and not allowed(group_for(g2, "CCBot")[1], "/")
print("ALL PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
