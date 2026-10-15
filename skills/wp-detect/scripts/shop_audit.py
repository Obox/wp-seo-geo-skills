#!/usr/bin/env python3
"""WooCommerce SEO audit: catalog content, product and category meta, Product schema, catalog indexation, faceted and
paginated archives, and shop versus category overlap. Read-only.

  python3 shop_audit.py https://shop.example --wp "wp --path=/srv/site"      # full depth
  python3 shop_audit.py https://shop.example                                 # URL only (Store API + rendered pages)
  python3 shop_audit.py URL --wp ... --sample 8 --limit 1000

With --wp, catalog data comes from woo_catalog.php (products, categories, indexation) and stored SEO meta from
seo_meta.php. Without it, products and categories come from the public Store API (wc/store/v1) and indexation is
limited to rendered checks. Price, stock, SKU, and GTIN are read as context only.
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from urllib.parse import urlencode

import wsg
from fetch import analyze, fetch


def store_api(base, path, limit):
    out, page = [], 1
    while len(out) < limit:
        r = fetch(f"{base}/wp-json/wc/store/v1/{path}{'&' if '?' in path else '?'}per_page=100&page={page}")
        if r["status"] != 200:
            return out if out else None
        try:
            rows = json.loads(r["body"])
        except ValueError:
            return out if out else None
        if not rows:
            break
        out += rows
        if len(rows) < 100:
            break
        page += 1
    return out[:limit]


def strip(html):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


def words(html):
    t = strip(html)
    return len(t.split()) if t else 0


def nodes_of(data):
    out = []
    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            if "@graph" in n:
                walk(n["@graph"])
            out.append(n)
            for k, v in n.items():
                if k != "@graph" and isinstance(v, (dict, list)):
                    walk(v)
    walk(data)
    return out


def types(n):
    t = n.get("@type")
    return t if isinstance(t, list) else [t] if t else []


def page_facts(url):
    r = fetch(url)
    if r["error"] or r["status"] != 200 or "html" not in r["headers"].get("content-type", ""):
        return {"url": url, "status": r["status"], "error": r["error"], "final_url": r["url"]}
    a = analyze(r["body"], r["url"])
    products, offers, ratings, emitters = [], [], [], defaultdict(int)
    for blk, data in zip(a["jsonld"], a["jsonld_data"]):
        for n in nodes_of(data):
            ts = types(n)
            if "Product" in ts or "ProductGroup" in ts:
                products.append(n)
                emitters[blk["emitter"]] += 1
            if "Offer" in ts or "AggregateOffer" in ts:
                offers.append(n)
            if "AggregateRating" in ts:
                ratings.append(n)
    return {"url": url, "final_url": r["url"], "status": r["status"], "title": a["title"], "h1": a["h1"], "robots": a["robots"],
            "x_robots": r["headers"].get("x-robots-tag"), "canonical": a["canonical"], "description": a["description"],
            "word_count": a["word_count"], "products": products, "offers": offers, "ratings": ratings, "product_emitters": dict(emitters),
            "microdata": a["microdata"], "body_class": a["body_class"]}


def noindex(f):
    return "noindex" in (",".join(f.get("robots") or []) + "," + (f.get("x_robots") or "")).lower()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--wp")
    ap.add_argument("--sample", type=int, default=5, help="products rendered and schema-checked")
    ap.add_argument("--limit", type=int, default=500, help="products read from the catalog")
    args = ap.parse_args()
    base = wsg.base_of(args.url)
    F, not_checked = [], []

    # ---- catalog
    products, cats, idx, access = [], [], None, "wp-cli" if args.wp else "url"
    if args.wp:
        try:
            products = wsg.run_php(args.wp, "woo_catalog.php", "products", args.limit).get("products", [])
            cats = wsg.run_php(args.wp, "woo_catalog.php", "categories").get("categories", [])
            idx = wsg.run_php(args.wp, "woo_catalog.php", "indexation")
        except (RuntimeError, ValueError) as e:
            print(json.dumps({"error": f"woo_catalog.php failed: {e}"}))
            sys.exit(2)
        if isinstance(idx, dict) and idx.get("error"):
            print(json.dumps({"error": idx["error"]}))
            sys.exit(2)
    else:
        sp = store_api(base, "products", args.limit)
        if sp is None:
            print(json.dumps({"error": "No WooCommerce Store API at /wp-json/wc/store/v1/ and no --wp: not a WooCommerce site, or the API is blocked"}))
            sys.exit(2)
        for p in sp:
            imgs = p.get("images") or []
            products.append({"id": p["id"], "name": p["name"], "type": p.get("type"), "status": "publish", "url": p.get("permalink"),
                             "visibility": None, "stock_status": "instock" if p.get("is_in_stock") else "outofstock",
                             "short_words": words(p.get("short_description")), "long_words": words(p.get("description")),
                             "short_hash": strip(p.get("short_description")).lower() or None, "long_hash": strip(p.get("description")).lower() or None,
                             "images": len(imgs), "images_missing_alt": [i.get("id") for i in imgs if not (i.get("alt") or "").strip()],
                             "categories": [c["id"] for c in p.get("categories") or []], "has_sku": bool(p.get("sku")), "has_gtin": None,
                             "has_price": bool((p.get("prices") or {}).get("price")), "variations": len(p.get("variations") or [])})
        for c in store_api(base, "products/categories", 500) or []:
            cats.append({"id": c["id"], "name": c["name"], "slug": c.get("slug"), "url": c.get("permalink"), "products": c.get("count", 0),
                         "desc_words": words(c.get("description")), "thin": c.get("count", 0) < 3 or words(c.get("description")) < 50})
        not_checked += ["private and draft products (the Store API lists published products only)", "catalog visibility (hidden or search-only)", "GTIN", "stored SEO meta", "empty categories (the Store API hides them)",
                        "builder that owns each long description"]
    pub = [p for p in products if p.get("status") == "publish" and p.get("type") != "variation"]

    # ---- product content
    default_cats = {c["id"] for c in cats if c.get("slug") == "uncategorized"}
    orphans = [p for p in pub if p.get("visibility") not in ("hidden", "search") and not set(p.get("categories") or []) - default_cats]
    if orphans:
        F.append(wsg.finding("medium", "Products with no category (or only Uncategorized): no category page links to them", [p["url"] for p in orphans][:50],
                             owner="content", fix="Assign a real category in WooCommerce (a catalog decision for the user; this pack does not change product terms)",
                             code="product-uncategorized"))
    nodesc = [p for p in pub if not p["short_words"] and not p["long_words"]]
    if nodesc:
        F.append(wsg.finding("high", "Products with no description at all", [p["url"] for p in nodesc][:50], f"{len(nodesc)} product(s)", "content",
                             "Write a short description (woo_catalog.php set short) and a long description (builder_content.php or the product editor)", "product-no-description"))
    thin = [p for p in pub if p not in nodesc and p["long_words"] < 50]
    if thin:
        F.append(wsg.finding("review", "Products with a thin long description (under 50 words)", [p["url"] for p in thin][:50],
                             {p["url"]: p["long_words"] for p in thin[:25]}, "content", "Add use, materials, sizing, care, and buyer questions", "product-thin"))
    for field, label in (("long_hash", "long description"), ("short_hash", "short description")):
        groups = defaultdict(list)
        for p in pub:
            if p.get(field):
                groups[p[field]].append(p["url"])
        for urls in groups.values():
            if len(urls) > 1:
                F.append(wsg.finding("medium", f"Identical {label} on several products", urls[:25], f"{len(urls)} products share it", "content",
                                     "Boilerplate or manufacturer copy: give each product its own text, starting with the best sellers", f"product-duplicate-{field.split('_')[0]}"))
    noimg = [p for p in pub if not p["images"]]
    if noimg:
        F.append(wsg.finding("medium", "Products without an image", [p["url"] for p in noimg][:50], f"{len(noimg)} product(s)", "content", code="product-no-image"))
    alt = [p for p in pub if p["images_missing_alt"]]
    if alt:
        F.append(wsg.finding("low", "Product images without alt text", [p["url"] for p in alt][:50],
                             {str(p["id"]): p["images_missing_alt"] for p in alt[:25]}, "content",
                             "builder_content.php edit <product_id> b64:<edits> with {\"op\":\"set_alt\",\"attachment_id\":N,\"alt\":\"...\"} (10 products per batch)", "product-image-alt"))
    if args.wp:
        nogtin = [p for p in pub if p.get("has_gtin") is False]
        if nogtin and len(nogtin) == len(pub):
            F.append(wsg.finding("info", "No product has a GTIN, UPC, EAN, or ISBN", evidence=f"{len(nogtin)} product(s)", owner="WooCommerce",
                                 fix="Add it in WooCommerce (Inventory → GTIN, UPC, EAN, or ISBN) where the product has one. Read-only for this pack", code="product-no-gtin"))

    # ---- categories
    for c in cats:
        if c["products"] == 0:
            F.append(wsg.finding("review", "Empty product category", c["url"], c["name"], "seo-suite",
                                 "Noindex it in the suite, or leave it out of menus and the sitemap until it has products", "category-empty"))
        elif c.get("thin"):
            F.append(wsg.finding("review", "Thin product category (few products or little description)", c["url"],
                                 {"products": c["products"], "description_words": c["desc_words"]}, "content",
                                 "Add an intro that answers what the range covers and how to choose (woo_catalog.php set catdesc)", "category-thin"))

    # ---- stored meta
    meta_sources = "not measured (no WP-CLI)"
    if args.wp:
        objs = [{"kind": "post", "id": p["id"]} for p in pub] + [{"kind": "term", "id": c["id"]} for c in cats]
        stored = wsg.stored_meta(args.wp, objs)
        if "error" in stored:
            meta_sources = f"not measured ({stored['error'][:120]})"
        else:
            src = defaultdict(int)
            for (kind, _id), f in stored.items():
                label = "product" if kind == "post" else "product_cat"
                src[f"{label} title: {'stored' if f.get('title') else 'template'}"] += 1
                src[f"{label} description: {'stored' if f.get('description') else 'template'}"] += 1
            meta_sources = dict(src)

    # ---- indexation (WP-CLI)
    sev_map = {"high": "high", "medium": "medium", "review": "review", "low": "low", "info": "info", "critical": "critical"}
    if idx:
        if idx.get("coming_soon"):
            F.append(wsg.finding("critical", "WooCommerce coming soon mode is on", base, {"store_pages_only": idx.get("store_pages_only")}, "WooCommerce",
                                 "Crawlers see a placeholder. Turn it off in WooCommerce → Settings → Site visibility when the shop is live", "coming-soon"))
        for f in idx.get("findings", []):
            code = "variation-canonical" if "variation" in f["finding"] else "shop-indexation"
            F.append(wsg.finding(sev_map.get(f.get("severity"), "medium"), f["finding"][0].upper() + f["finding"][1:], f.get("url"), owner="seo-suite", code=code))
    else:
        soon = [u for u in (base + "/", base + "/shop/") if re.search(r"wp-block-woocommerce-coming-soon|woocommerce/coming-soon", fetch(u)["body"][:500000])]
        if soon:
            F.append(wsg.finding("critical", "WooCommerce coming soon mode is on", soon, {"store_pages_only": base + "/" not in soon}, "WooCommerce",
                                 "Crawlers see a placeholder. Turn it off in WooCommerce → Settings → Site visibility when the shop is live", "coming-soon"))
        sm_urls = {wsg.norm(u) for u in (wsg.sitemap_discover(base) or {}).get("urls", [])}
        for label, slug in (("Cart", "cart"), ("Checkout", "checkout"), ("My account", "my-account")):
            u = f"{base}/{slug}/"
            f = page_facts(u)
            if f.get("status") != 200:
                not_checked.append(f"{label} page (not at /{slug}/; needs WP-CLI to find it)")
                continue
            if not noindex(f):
                F.append(wsg.finding("high", f"{label} page is indexable", u, owner="seo-suite", code="shop-indexation"))
            if wsg.norm(u) in sm_urls:
                F.append(wsg.finding("medium", f"{label} page is in the sitemap", u, owner="seo-suite", code="shop-indexation"))
        not_checked.append("hidden and out-of-stock product indexation, variation URL canonical (needs WP-CLI)")

    # ---- shop page, facets, pagination, shop versus category
    shop_url = ((idx or {}).get("pages") or {}).get("shop", {}).get("url")
    if not shop_url:
        for cand in (base + "/shop/", base + "/?post_type=product"):
            r = fetch(cand)
            if r["status"] == 200 and "woocommerce" in r["body"][:200000]:
                shop_url = r["url"]
                break
    archives = [u for u in [shop_url] + [c["url"] for c in sorted(cats, key=lambda c: -c["products"])[:1] if c["products"]] if u]
    facet_rows, pag_rows = [], []
    for arch in archives:
        clean = page_facts(arch)
        for q in ({"orderby": "price"}, {"min_price": "1", "max_price": "1000"}, {"rating_filter": "4"}):
            u = arch + ("&" if "?" in arch else "?") + urlencode(q)
            f = page_facts(u)
            if f.get("status") != 200:
                continue
            canon = (f.get("canonical") or [None])[0]
            ok = noindex(f) or (canon and wsg.norm(canon) == wsg.norm(clean.get("final_url") or arch))
            facet_rows.append({"url": u, "canonical": canon, "noindex": noindex(f), "handled": bool(ok)})
            if not ok:
                F.append(wsg.finding("medium", "Sort or filter URL is indexable on its own", u, {"canonical": canon, "robots": f.get("robots")}, "seo-suite",
                                     "Canonical to the clean archive or noindex,follow; with no SEO suite, core prints no archive canonical", "facet-indexable"))
        p2 = arch.rstrip("/") + "/page/2/" if "?" not in arch else arch + "&paged=2"
        f2 = page_facts(p2)
        pag_rows.append({"url": p2, "status": f2.get("status"), "canonical": (f2.get("canonical") or [None])[0], "noindex": noindex(f2) if f2.get("status") == 200 else None})
        if f2.get("status") == 200 and wsg.norm(f2.get("final_url")) == wsg.norm(p2):
            canon = (f2.get("canonical") or [None])[0]
            if canon and wsg.norm(canon) == wsg.norm(clean.get("final_url") or arch):
                F.append(wsg.finding("medium", "Paginated archive canonicalizes to page 1", p2, canon, "seo-suite",
                                     "Page 2 and later should canonicalize to themselves so their products are discovered", "pagination-canonical"))
            if noindex(f2):
                F.append(wsg.finding("review", "Paginated archive is noindex", p2, f2.get("robots"), "seo-suite", code="pagination-noindex"))
        if arch == shop_url:
            shop_facts = clean
    if shop_url and cats:
        top = max(cats, key=lambda c: c["products"])
        if top["products"]:
            cf = page_facts(top["url"])
            sh = shop_facts if shop_url in archives else page_facts(shop_url)
            def head(f):
                return set(wsg.tokens(re.split(r" [-–|] ", f.get("title") or "")[0])) | set(wsg.tokens(" ".join(f.get("h1") or [])))
            hs, hc = head(sh), head(cf)
            shared = hs & hc
            if shared and (shared == hs or shared == hc):
                F.append(wsg.finding("medium", "Shop page and top category target the same terms", [shop_url, top["url"]],
                                     {"shared_terms": sorted(shared), "shop_title": sh.get("title"), "category_title": cf.get("title")}, "content",
                                     "Give the shop page the broad store term and each category its own range term", "shop-category-overlap"))
    else:
        not_checked.append("shop page (not found)")

    # ---- Product schema on a sample of products
    sample = []
    by_state = [p for p in pub if p.get("visibility") in (None, "visible", "catalog")]
    picks = [next((p for p in by_state if p["type"] == "variable"), None), next((p for p in by_state if p["stock_status"] == "outofstock"), None)]
    picks = [p for p in picks if p] + [p for p in by_state if p not in picks]
    for p in picks[:args.sample]:
        f = page_facts(p["url"])
        row = {"url": p["url"], "type": p["type"], "stock": p["stock_status"], "status": f.get("status"), "product_emitters": f.get("product_emitters"),
               "microdata_product": "Product" in (f.get("microdata") or [])}
        sample.append(row)
        if f.get("status") != 200:
            continue
        top_products = [n for n in f["products"] if n.get("name") or n.get("offers")]
        owners = set(f["product_emitters"]) | ({"theme-microdata"} if row["microdata_product"] else set())
        if not top_products and not row["microdata_product"]:
            F.append(wsg.finding("medium", "No Product structured data", p["url"], owner="seo-suite",
                                 fix="Decide who owns Product (wp-detect product_schema_owner); SureRank free removes WooCommerce's block", code="schema-no-product"))
            continue
        if len(owners) > 1:
            F.append(wsg.finding("high", "Product emitted by more than one system", p["url"], sorted(owners), "seo-suite",
                                 "Keep the wp-detect owner; turn the other off through its adapter switch", "schema-duplicate-product"))
        offers = f["offers"]
        if not offers:
            F.append(wsg.finding("high", "Product has no Offer (price and availability)", p["url"], owner=next(iter(owners), None), code="schema-no-offer"))
        avail = [str(o.get("availability") or "") for o in offers if o.get("availability")]
        row["availability"] = sorted({a.rsplit("/", 1)[-1] for a in avail})
        if p["stock_status"] == "outofstock" and avail and not any(a.endswith("OutOfStock") for a in avail):
            F.append(wsg.finding("high", "Out-of-stock product marked as available in schema", p["url"], avail, next(iter(owners), None), code="schema-availability"))
        if p["stock_status"] == "instock" and any(a.endswith("OutOfStock") for a in avail):
            F.append(wsg.finding("medium", "In-stock product marked OutOfStock in schema", p["url"], avail, next(iter(owners), None), code="schema-availability"))
        if f["ratings"]:
            row["aggregate_rating"] = True

    # ---- stats and output
    stats = {
        "products_read": len(products), "published": len(pub),
        "by_type": {t: sum(1 for p in pub if p["type"] == t) for t in sorted({p["type"] for p in pub if p["type"]})},
        "out_of_stock": sum(1 for p in pub if p["stock_status"] == "outofstock"),
        "hidden_or_search_only": sum(1 for p in pub if p.get("visibility") in ("hidden", "search")) if args.wp else None,
        "categories": len(cats), "empty_categories": sum(1 for c in cats if c["products"] == 0),
    }
    F = wsg.sort_findings(F)
    summary = defaultdict(int)
    for f in F:
        summary[f["severity"]] += 1
    print(json.dumps({"base": base, "access": access, "stats": stats, "meta_sources": meta_sources, "summary": dict(summary), "findings": F,
                      "facets": facet_rows, "pagination": pag_rows, "schema_sample": sample, "indexation": {k: v for k, v in (idx or {}).items() if k != "findings"} or None,
                      "not_checked": not_checked}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
