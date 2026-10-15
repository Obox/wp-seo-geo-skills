#!/usr/bin/env python3
"""Structured data check for one URL: every JSON-LD entity, who emitted it, required and recommended properties
for Google rich results, duplicates across emitters, and broken @id references. Read-only.

  python3 schema_check.py https://example.com/product/blue-widget/
  python3 schema_check.py https://example.com/post/ --json      # include the flattened entities

Rules follow Google Search Central structured data docs (Docs-only: the pack does not run Google's validator).
Use Google's Rich Results Test for the final verdict on a live URL.
"""
import argparse
import json
import sys
from collections import defaultdict

import wsg
from fetch import analyze, fetch

ARTICLE = {"Article", "BlogPosting", "NewsArticle", "TechArticle"}
BUSINESS_HINT = ("LocalBusiness", "Store", "Restaurant", "Dentist", "Plumber", "AutoRepair", "MedicalBusiness", "LegalService", "HomeAndConstructionBusiness")

# type -> (required, recommended). A tuple inside a list means "any one of".
RULES = {
    "Product": ([("offers", "review", "aggregateRating"), "name"], ["image", "description", "brand", ("sku", "gtin", "gtin8", "gtin12", "gtin13", "gtin14", "mpn"), "offers"]),
    "Offer": (["price|priceSpecification", "priceCurrency|priceSpecification"], ["availability", "url", "priceValidUntil", "itemCondition", "shippingDetails", "hasMerchantReturnPolicy"]),
    "AggregateOffer": (["lowPrice", "priceCurrency"], ["highPrice", "offerCount"]),
    "Article": ([], ["headline", "image", "datePublished", "dateModified", "author"]),
    "BreadcrumbList": (["itemListElement"], []),
    "FAQPage": (["mainEntity"], []),
    "Question": (["name", "acceptedAnswer"], []),
    "Organization": (["name"], ["url", "logo", "sameAs"]),
    "LocalBusiness": (["name", "address"], ["telephone", "url", "geo", "openingHoursSpecification", "priceRange", "image"]),
    "PostalAddress": ([], ["streetAddress", "addressLocality", "postalCode", "addressCountry"]),
    "WebSite": (["name", "url"], []),
    "AggregateRating": (["ratingValue", ("ratingCount", "reviewCount")], ["bestRating"]),
    "Review": (["reviewRating", "author"], ["itemReviewed"]),
    "VideoObject": (["name", "thumbnailUrl", "uploadDate"], ["description", "contentUrl", "duration"]),
    "Event": (["name", "startDate", "location"], ["endDate", "eventStatus", "image", "offers"]),
    "Recipe": (["name", "image"], ["author", "recipeIngredient", "recipeInstructions", "totalTime"]),
    "Person": (["name"], []),
    "ImageObject": ([("url", "contentUrl")], []),
}
SINGLETON = {"Organization", "WebSite", "Product", "BreadcrumbList", "FAQPage", "LocalBusiness"} | ARTICLE


def types_of(n):
    t = n.get("@type")
    return [x for x in (t if isinstance(t, list) else [t]) if isinstance(x, str)]


def flatten(node, emitter, out, parent=None, key=None):
    if isinstance(node, list):
        for x in node:
            flatten(x, emitter, out, parent, key)
    elif isinstance(node, dict):
        if "@graph" in node:
            flatten(node["@graph"], emitter, out)
        if types_of(node):
            out.append({"emitter": emitter, "types": types_of(node), "id": node.get("@id"), "node": node, "parent": parent, "key": key})
        for k, v in node.items():
            if k not in ("@graph", "@context") and isinstance(v, (dict, list)):
                flatten(v, emitter, out, types_of(node)[0] if types_of(node) else parent, k)


def has(node, prop, index):
    for alt in prop.split("|"):
        v = node.get(alt)
        if isinstance(v, dict) and set(v) == {"@id"}:
            v = index.get(v["@id"], v)
        if v not in (None, "", [], {}):
            return True
    return False


def rule_key(types):
    for t in types:
        if t in RULES:
            return t
        if t in ARTICLE:
            return "Article"
        if t.endswith(BUSINESS_HINT) or t in BUSINESS_HINT:
            return "LocalBusiness"
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    r = fetch(args.url)
    if r["error"] or r["status"] != 200:
        print(json.dumps({"url": args.url, "error": r["error"] or f"HTTP {r['status']}"}))
        sys.exit(2)
    a = analyze(r["body"], r["url"])
    ents = []
    for blk, data in zip(a["jsonld"], a["jsonld_data"]):
        if data is None:
            continue
        flatten(data, blk["emitter"], ents)
    index = {e["id"]: e["node"] for e in ents if e["id"]}
    F = []
    for blk in a["jsonld"]:
        if not blk["valid_json"]:
            F.append(wsg.finding("high", "JSON-LD block is not valid JSON", args.url, blk["attrs"], blk["emitter"], code="invalid-json"))

    for e in ents:
        n = e["node"]
        rk = rule_key(e["types"])
        label = "/".join(e["types"])
        if set(n) <= {"@type", "@id"} and e["id"]:
            continue  # a reference stub
        if rk:
            req, rec = RULES[rk]
            for p in req:
                alts = p if isinstance(p, tuple) else (p,)
                if not any(has(n, x, index) for x in alts):
                    F.append(wsg.finding("high", f"{label}: missing required '{' or '.join(alts)}'", args.url, {"emitter": e["emitter"], "@id": e["id"]}, e["emitter"], code="required"))
            nested = e["parent"] is not None and e["key"] not in (None, "@graph")
            for p in ([] if nested and rk in ("Organization", "Person", "ImageObject", "WebSite") else rec):
                alts = p if isinstance(p, tuple) else (p,)
                if not any(has(n, x, index) for x in alts):
                    F.append(wsg.finding("low", f"{label}: missing recommended '{' or '.join(alts)}'", args.url, {"emitter": e["emitter"], "@id": e["id"]}, e["emitter"], code="recommended"))
        if rk == "BreadcrumbList":
            items = n.get("itemListElement") or []
            items = items if isinstance(items, list) else [items]
            for i, it in enumerate(items):
                if not isinstance(it, dict):
                    continue
                if it.get("position") != i + 1 and str(it.get("position")) != str(i + 1):
                    F.append(wsg.finding("medium", "BreadcrumbList positions are not 1..n in order", args.url, [x.get("position") for x in items if isinstance(x, dict)], e["emitter"], code="breadcrumb-position"))
                    break
                if i < len(items) - 1 and not (it.get("item") or (isinstance(it.get("item"), dict))):
                    F.append(wsg.finding("medium", f"Breadcrumb item {i + 1} has no 'item' URL (only the last item may omit it)", args.url, owner=e["emitter"], code="breadcrumb-item"))
        if rk == "FAQPage":
            F.append(wsg.finding("info", "FAQPage: Google shows FAQ rich results only for well-known government and health sites (Search Central, Aug 2023; Docs-only). The markup stays valid and can help AI answers", args.url, owner=e["emitter"], code="faq-eligibility"))
        if "HowTo" in e["types"]:
            F.append(wsg.finding("info", "HowTo rich results were retired by Google (Search Central, Sept 2023; Docs-only)", args.url, owner=e["emitter"], code="howto-retired"))
        if rk == "Product":
            offers = n.get("offers")
            offers = offers if isinstance(offers, list) else [offers] if offers else []
            for o in offers:
                if isinstance(o, dict) and "availability" in o and not str(o["availability"]).startswith(("http://schema.org/", "https://schema.org/")):
                    F.append(wsg.finding("medium", "Offer availability is not a schema.org URL", args.url, o["availability"], e["emitter"], code="availability"))
        for k, v in n.items():
            if isinstance(v, dict) and set(v) == {"@id"} and v["@id"] not in index and "#" in str(v["@id"]):
                F.append(wsg.finding("low", f"{label}.{k} references @id {v['@id']} that is not defined on this page", args.url, owner=e["emitter"], code="dangling-id"))

    by = defaultdict(lambda: defaultdict(set))
    for e in ents:
        if e["parent"] is not None and e["key"] not in (None, "@graph"):
            continue  # nested property values (author Person, offers Offer) are not top-level duplicates
        for t in e["types"]:
            key = "Article" if t in ARTICLE else t
            if key in SINGLETON:
                by[key][e["emitter"]].add(e["id"] or id(e["node"]))
    for t, emitters in by.items():
        if len(emitters) > 1:
            F.append(wsg.finding("high" if t == "Product" else "medium", f"{t} emitted by more than one system", args.url, {k: len(v) for k, v in emitters.items()}, "seo-suite",
                                 "Keep the owner named by wp-detect and turn the other off through its adapter switch", "duplicate-entity"))
        elif sum(len(v) for v in emitters.values()) > 1 and t in ("Product", "Organization", "WebSite", "BreadcrumbList"):
            F.append(wsg.finding("medium", f"Several separate {t} entities from the same emitter", args.url, {k: len(v) for k, v in emitters.items()}, list(emitters)[0], code="duplicate-entity-same"))
    if a["microdata"]:
        F.append(wsg.finding("medium" if set(a["microdata"]) & {"Product", "Article", "BlogPosting", "BreadcrumbList", "WPHeader", "WPFooter"} and ents else "low",
                             "Theme microdata on the page", args.url, a["microdata"], "theme", "Turn off theme schema with the switch in the theme adapter", "microdata"))

    out = {"url": args.url, "final_url": r["url"], "blocks": [(b["emitter"], b["types"]) for b in a["jsonld"]],
           "entities": [{"emitter": e["emitter"], "types": e["types"], "id": e["id"], "nested_in": e["parent"]} for e in ents],
           "findings": wsg.sort_findings(F)}
    if args.json:
        out["data"] = a["jsonld_data"]
    print(json.dumps(out, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
