#!/usr/bin/env python3
"""
Zero-dependency static Blog + SEO + GEO + RSS builder for pereska.app/blog/.

Reads:
  - content/product.json            (single source of truth for Pereska 2.0)
  - content/blog/*.json             (GKP-backed structured blog posts)
  - content/guides/*.json           (used to cross-link & keep sitemap/llms.txt unified)

Validates strictly:
  - Every post MUST include real `keyword_evidence` (Google Keyword Planner data)
  - meta_title <= 60 chars, description <= 155 chars
  - Zero em-dashes (U+2014)
  - Zero banned AI-cliche phrases (deterministic De-AI lint)
  - Required FAQs, external botanical references, and verified Pereska 2.0 CTA

Generates:
  - site/blog/<slug>/index.html     (BlogPosting + BreadcrumbList + FAQPage + MobileApplication JSON-LD)
  - site/blog/<slug>.md             (clean Markdown companion for AI search engines / GEO)
  - site/blog/index.html            (Pereska 2.0 Studio Blog Hub with category filters)
  - site/blog/feed.xml              (valid RSS 2.0 feed)
  - Updates site/sitemap.xml, site/llms.txt, site/llms-full.txt, and site/_headers
    with BOTH guides and blog posts so nothing is ever clobbered.

Usage:
    python3 tools/blog/build_blog.py
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "seo"))

import build_guides as guides_mod  # noqa: E402

BLOG_CONTENT_DIR = ROOT / "content" / "blog"
BLOG_SITE_DIR = ROOT / "site" / "blog"
GUIDES_CONTENT_DIR = ROOT / "content" / "guides"
SITE_DIR = ROOT / "site"

# Deterministic De-AI lint: catches classic LLM tells before any post can build.
BANNED_AI_PHRASES = [
    "in today's fast-paced",
    "in the world of",
    "let's dive in",
    "dive deep into",
    "delve into",
    "rich tapestry",
    "game-changer",
    "game changer",
    "testament to",
    "unlock the secrets",
    "elevate your",
    "seamless experience",
    "whether you're a beginner or",
    "whether you are a seasoned",
    "it's worth noting that",
    "it is worth noting that",
    "in conclusion,",
    "to sum up,",
    "at the end of the day",
    "not only ... but also",
    "look no further",
    "vibrant addition",
    "stunning centerpiece",
    "unmistakable charm",
    "boasts a",
    "showcases a",
]

BLOG_EXTRA_CSS = """
.blog-filters{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 28px}
.filter-btn{border:1px solid var(--line);background:var(--paper);color:var(--ink);padding:8px 14px;border-radius:999px;font-size:13.5px;font-weight:600;cursor:pointer;transition:all .15s;font-family:inherit}
.filter-btn:hover{border-color:var(--emerald);color:var(--emerald)}
.filter-btn.active{background:var(--cta);color:#fff;border-color:var(--cta)}

.featured-post{display:grid;grid-template-columns:1.35fr .65fr;gap:28px;background:var(--paper);border:1px solid var(--line);border-radius:24px;padding:32px;margin:0 0 32px;box-shadow:var(--shadow);text-decoration:none;transition:transform .16s,border-color .16s}
.featured-post:hover{transform:translateY(-2px);border-color:var(--emerald)}
.featured-post .tag{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;font-weight:700;letter-spacing:.09em;text-transform:uppercase;color:var(--emerald);background:var(--emerald-soft);padding:5px 11px;border-radius:999px;margin-bottom:14px}
.featured-post h2{margin:0 0 12px;font-size:clamp(24px,3vw,34px);line-height:1.16;color:var(--ink)}
.featured-post p{margin:0 0 16px;font-size:16px;color:var(--ink-2)}
.featured-meta{display:flex;flex-wrap:wrap;gap:14px;font-size:13px;font-weight:600;color:var(--muted)}
.featured-side{background:var(--obsidian);color:#F4F9F6;border-radius:18px;padding:24px;display:flex;flex-direction:column;justify-content:space-between;border:1px solid rgba(85,217,160,.2)}
.featured-side .kicker{font-size:11px;font-weight:700;letter-spacing:.11em;text-transform:uppercase;color:var(--mint);margin-bottom:8px}
.featured-side p{margin:0;font-size:14.5px;color:rgba(244,249,246,.82);line-height:1.55}
.featured-side .read-link{margin-top:16px;font-size:14px;font-weight:700;color:var(--mint)}

.stakes-box{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin:0 0 28px}
.stakes-label{font-size:11px;font-weight:800;letter-spacing:.11em;text-transform:uppercase;color:var(--amber);margin-bottom:6px}
.stakes-box p{margin:0;color:var(--ink);font-size:16px;line-height:1.6}

.card-meta{margin-top:auto;padding-top:14px;font-size:12.5px;font-weight:600;color:var(--muted);display:flex;justify-content:space-between;gap:10px}
.rss-link{display:inline-flex;align-items:center;gap:6px;font-size:13px;font-weight:700;color:var(--mint);text-decoration:none;margin-top:12px}
.rss-link:hover{text-decoration:underline;color:#fff}

@media (max-width:860px){
  .featured-post{grid-template-columns:1fr;padding:24px}
}
"""


def validate_posts(all_posts: List[Dict[str, Any]], guide_slugs: set[str]) -> None:
    seen_slugs: set[str] = set()
    for p in all_posts:
        slug = p["slug"]
        if slug in seen_slugs:
            raise ValueError(f"Duplicate blog slug: {slug}")
        if slug in guide_slugs:
            raise ValueError(f"Blog slug collides with guide slug: {slug}")
        seen_slugs.add(slug)

        guides_mod.validate_iso_date(p["date_published"], f"{slug}.date_published")
        guides_mod.validate_iso_date(p.get("date_modified", p["date_published"]), f"{slug}.date_modified")

        if len(p["meta_title"]) > 60:
            raise ValueError(
                f"{slug}: meta_title too long ({len(p['meta_title'])} > 60): {p['meta_title']!r}"
            )
        if len(p["description"]) > 155:
            raise ValueError(
                f"{slug}: description too long ({len(p['description'])} > 155): {p['description']!r}"
            )

        raw_blob = json.dumps(p, ensure_ascii=False)
        if "\u2014" in raw_blob:
            raise ValueError(f"{slug}: contains forbidden em-dash (U+2014)")

        # Enforce real Google Keyword Planner evidence on every single post
        ke = p.get("keyword_evidence")
        if not isinstance(ke, dict):
            raise ValueError(f"{slug}: missing required keyword_evidence object")
        for req_k in ("source", "captured_date", "primary_keyword", "avg_monthly_searches", "competition"):
            if not ke.get(req_k):
                raise ValueError(f"{slug}: keyword_evidence missing '{req_k}'")
        if "keyword planner" not in str(ke["source"]).lower():
            raise ValueError(f"{slug}: keyword_evidence.source must reference Google Keyword Planner")

        # Deterministic De-AI lint
        plain = guides_mod.collect_guide_plain_text(p).lower()
        for phrase in BANNED_AI_PHRASES:
            if phrase in plain:
                raise ValueError(f"{slug}: banned AI-cliche phrase detected: {phrase!r}")

        if not p.get("disclosure"):
            raise ValueError(f"{slug}: missing explicit disclosure")
        if not p.get("faqs") or len(p["faqs"]) < 3:
            raise ValueError(f"{slug}: requires at least 3 faqs for FAQPage/GEO")
        if not p.get("sources") or len(p["sources"]) < 2:
            raise ValueError(f"{slug}: requires at least 2 real external botanical sources")

        og_rel = p.get("og_image_path", "/assets/og.jpg")
        if og_rel not in guides_mod.IMAGE_DIMENSIONS or not (SITE_DIR / og_rel.lstrip("/")).exists():
            raise ValueError(f"{slug}: missing/unknown og_image_path {og_rel}")


def render_blog_post_html(
    p: Dict[str, Any],
    all_posts: List[Dict[str, Any]],
    all_guides: List[Dict[str, Any]],
    product: Dict[str, Any],
) -> str:
    base_url = product["site_url"]
    slug = p["slug"]
    ct = p.get("ct") or f"blog_{slug.replace('-', '_')[:26]}"
    canonical = f"{base_url}/blog/{slug}/"
    og_rel = p.get("og_image_path", "/assets/og.jpg")
    og_image = f"{base_url}{og_rel}"
    og_w, og_h = guides_mod.IMAGE_DIMENSIONS[og_rel]
    published = p["date_published"]
    modified = p.get("date_modified", published)
    read_time = guides_mod.compute_read_time(p)

    blog_node: Dict[str, Any] = {
        "@type": "BlogPosting",
        "@id": f"{canonical}#post",
        "headline": p["title"],
        "description": p["description"],
        "image": {"@type": "ImageObject", "url": og_image, "width": og_w, "height": og_h},
        "datePublished": published,
        "dateModified": modified,
        "author": {
            "@type": "Organization",
            "name": "Pereska Botanical Desk",
            "url": f"{base_url}/blog/",
        },
        "publisher": {
            "@type": "Organization",
            "name": product["publisher_name"],
            "url": product["publisher_url"],
            "logo": {
                "@type": "ImageObject",
                "url": f"{base_url}/assets/logo-dark-512.png",
                "width": 512,
                "height": 512,
            },
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
        "about": {"@id": product["app_entity_id"]},
        "keywords": ", ".join(p.get("keywords", [])),
    }

    graph: List[Dict[str, Any]] = [
        blog_node,
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Pereska", "item": f"{base_url}/"},
                {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{base_url}/blog/"},
                {"@type": "ListItem", "position": 3, "name": p["short_title"], "item": canonical},
            ],
        },
        {
            "@type": "MobileApplication",
            "@id": product["app_entity_id"],
            "name": product["name"],
            "operatingSystem": product["operating_system"],
            "applicationCategory": "ReferenceApplication",
            "offers": {
                "@type": "Offer",
                "price": product["pricing"]["download_price_usd"],
                "priceCurrency": "USD",
                "description": product["pricing"]["free_tier_summary"],
            },
            "installUrl": product["install_url"],
            "downloadUrl": product["play_store_url"],
            "url": f"{base_url}/",
            "image": f"{base_url}/assets/logo-dark-512.png",
            "publisher": {
                "@type": "Organization",
                "name": product["publisher_name"],
                "url": product["publisher_url"],
            },
        },
        {
            "@type": "FAQPage",
            "@id": f"{canonical}#faq",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": f["q"],
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": guides_mod.strip_markdown(f["a"]),
                    },
                }
                for f in p["faqs"]
            ],
        },
    ]

    ld_json = guides_mod.safe_json_ld({"@context": "https://schema.org", "@graph": graph})
    json.loads(ld_json.replace("<\\/", "</"))

    ios_u = guides_mod.ios_store_url(product, ct)
    play_u = guides_mod.play_store_url(product, ct)

    body_parts: List[str] = []
    body_parts.append(
        '<aside class="disclosure" aria-label="Botanical editorial note">'
        f'<strong>Editorial note:</strong> {guides_mod.render_inline(p["disclosure"], ios_u, play_u)}'
        "</aside>"
    )

    if p.get("stakes_hook"):
        body_parts.append(
            '<section class="stakes-box" aria-label="Why this matters">'
            '<div class="stakes-label">Why Getting This Right Matters</div>'
            f'<p>{guides_mod.render_inline(p["stakes_hook"], ios_u, play_u)}</p>'
            "</section>"
        )

    tldr_bullets = "".join(
        f"<li>{guides_mod.render_inline(b, ios_u, play_u)}</li>" for b in p.get("tldr_bullets", [])
    )
    body_parts.append(
        '<section class="tldr" aria-label="Quick answer">'
        '<div class="tldr-label">Direct Answer</div>'
        f'<p>{guides_mod.render_inline(p["tldr"], ios_u, play_u)}</p>'
        + (f"<ul>{tldr_bullets}</ul>" if tldr_bullets else "")
        + "</section>"
    )

    for sec in p.get("sections", []):
        if sec.get("heading"):
            body_parts.append(f'<h2>{guides_mod.render_inline(sec["heading"], ios_u, play_u)}</h2>')
        for para in sec.get("paragraphs", []):
            body_parts.append(f"<p>{guides_mod.render_inline(para, ios_u, play_u)}</p>")
        if sec.get("callout"):
            body_parts.append(
                f'<div class="callout">{guides_mod.render_inline(sec["callout"], ios_u, play_u)}</div>'
            )
        if sec.get("bullets"):
            items = "".join(
                f"<li>{guides_mod.render_inline(b, ios_u, play_u)}</li>" for b in sec["bullets"]
            )
            body_parts.append(f"<ul>{items}</ul>")
        if sec.get("table"):
            tbl = sec["table"]
            ths = "".join(f"<th>{html.escape(h)}</th>" for h in tbl["headers"])
            trs = []
            for row in tbl["rows"]:
                cells = row["cells"] if isinstance(row, dict) else row
                tds = "".join(f"<td>{guides_mod.render_inline(str(c), ios_u, play_u)}</td>" for c in cells)
                trs.append(f"<tr>{tds}</tr>")
            body_parts.append(
                f'<div class="table-wrap"><table><thead><tr>{ths}</tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table></div>'
            )
        for sub in sec.get("subsections", []):
            body_parts.append(f'<h3>{guides_mod.render_inline(sub["heading"], ios_u, play_u)}</h3>')
            for para in sub.get("paragraphs", []):
                body_parts.append(f"<p>{guides_mod.render_inline(para, ios_u, play_u)}</p>")
            if sub.get("bullets"):
                items = "".join(
                    f"<li>{guides_mod.render_inline(b, ios_u, play_u)}</li>" for b in sub["bullets"]
                )
                body_parts.append(f"<ul>{items}</ul>")
        if sec.get("cta"):
            body_parts.append(
                guides_mod.render_cta_box(product, ct, sec["cta"]["title"], sec["cta"]["subtitle"])
            )

    if p.get("sources"):
        src_items = "".join(
            f'<li><a href="{html.escape(s["url"])}" target="_blank" rel="noopener">{html.escape(s["label"])}</a>'
            + (f' ({html.escape(s["note"])})' if s.get("note") else "")
            + "</li>"
            for s in p["sources"]
        )
        body_parts.append(
            f'<section class="sources" aria-label="References">'
            f'<h2>Botanical References (Reviewed {html.escape(modified)})</h2>'
            f'<ul>{src_items}</ul></section>'
        )

    faq_items = "".join(
        f'<details{" open" if i == 0 else ""}><summary>{html.escape(f["q"])}</summary>'
        f'<p>{guides_mod.render_inline(f["a"], ios_u, play_u)}</p></details>'
        for i, f in enumerate(p["faqs"])
    )
    body_parts.append(f'<h2>Frequently Asked Questions</h2><div class="faq-list">{faq_items}</div>')

    if p.get("bottom_cta"):
        body_parts.append(
            guides_mod.render_cta_box(
                product, ct, p["bottom_cta"]["title"], p["bottom_cta"]["subtitle"]
            )
        )

    # Related reading: combine other blog posts + matching field guides
    related_items: List[str] = []
    for o in all_posts:
        if o["slug"] != slug and len(related_items) < 2:
            related_items.append(
                f'<a class="card" href="/blog/{o["slug"]}/">'
                f'<span class="tag">{html.escape(o.get("category", "Blog"))}</span>'
                f'<h3>{html.escape(o["short_title"])}</h3>'
                f'<p>{html.escape(o["card_summary"])}</p></a>'
            )
    guide_map = {g["slug"]: g for g in all_guides}
    for gslug in p.get("related_guide_slugs", []):
        if gslug in guide_map and len(related_items) < 3:
            g = guide_map[gslug]
            related_items.append(
                f'<a class="card" href="/guides/{g["slug"]}/">'
                f'<span class="tag">Field Guide · {html.escape(g.get("category", "Guide"))}</span>'
                f'<h3>{html.escape(g["short_title"])}</h3>'
                f'<p>{html.escape(g["card_summary"])}</p></a>'
            )
    for g in all_guides:
        if len(related_items) >= 3:
            break
        card_html = (
            f'<a class="card" href="/guides/{g["slug"]}/">'
            f'<span class="tag">Field Guide · {html.escape(g.get("category", "Guide"))}</span>'
            f'<h3>{html.escape(g["short_title"])}</h3>'
            f'<p>{html.escape(g["card_summary"])}</p></a>'
        )
        if card_html not in related_items:
            related_items.append(card_html)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(p["meta_title"])}</title>
<meta name="description" content="{html.escape(p["description"])}">
<meta name="theme-color" content="#071C12">
<meta name="apple-itunes-app" content="app-id={product['app_id']}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" type="text/markdown" href="{base_url}/blog/{slug}.md">
<link rel="alternate" type="application/rss+xml" title="Pereska Blog RSS" href="{base_url}/blog/feed.xml">
<link rel="icon" type="image/png" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Pereska">
<meta property="og:title" content="{html.escape(p["title"])}">
<meta property="og:description" content="{html.escape(p["description"])}">
<meta property="og:image" content="{html.escape(og_image)}">
<meta property="og:image:width" content="{og_w}">
<meta property="og:image:height" content="{og_h}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(p["title"])}">
<meta name="twitter:description" content="{html.escape(p["description"])}">
<meta name="twitter:image" content="{html.escape(og_image)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400;1,600&display=swap" rel="stylesheet">
<script type="application/ld+json">
{ld_json}
</script>
<style>{guides_mod.SHARED_CSS}{BLOG_EXTRA_CSS}</style>
</head>
<body>
{guides_mod.render_nav(product, ct)}
<section class="hero">
  <div class="wrap"><div class="narrow">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a href="/">Pereska</a><span>/</span><a href="/blog/">Blog</a><span>/</span><span>{html.escape(p["short_title"])}</span>
    </nav>
    <div class="eyebrow">{html.escape(p.get("category", "Cactus Journal"))}</div>
    <h1>{html.escape(p["title"])}</h1>
    <p class="lead">{html.escape(p["subtitle"])}</p>
    <div class="meta-row">
      <span>Pereska Botanical Desk</span>
      <span>Published {html.escape(published)}</span>
      <span>{html.escape(read_time)}</span>
    </div>
  </div></div>
</section>
<main class="article-body">
  <div class="wrap"><article class="narrow">
    {"".join(body_parts)}
  </article></div>
</main>
<section class="related">
  <div class="wrap">
    <h2>Keep Reading</h2>
    <div class="cards">{"".join(related_items)}</div>
  </div>
</section>
{guides_mod.render_footer(product, ct)}
</body>
</html>
"""


def render_blog_markdown(p: Dict[str, Any], product: Dict[str, Any]) -> str:
    base_url = product["site_url"]
    slug = p["slug"]
    modified = p.get("date_modified", p["date_published"])
    lines: List[str] = [
        f"# {p['title']}",
        "",
        f"> {p['subtitle']}",
        "",
        f"- Canonical URL: {base_url}/blog/{slug}/",
        f"- Publisher: {product['publisher_name']} (makers of {product['name']})",
        f"- Published: {p['date_published']} (Reviewed {modified})",
        "",
        f"**Editorial note:** {p['disclosure']}",
        "",
    ]
    if p.get("stakes_hook"):
        lines.extend(["## Why Getting This Right Matters", "", p["stakes_hook"], ""])
    lines.extend(["## Direct Answer", "", p["tldr"], ""])
    for b in p.get("tldr_bullets", []):
        lines.append(f"- {b}")
    if p.get("tldr_bullets"):
        lines.append("")

    for sec in p.get("sections", []):
        if sec.get("heading"):
            lines.extend([f"## {sec['heading']}", ""])
        for para in sec.get("paragraphs", []):
            lines.extend([para, ""])
        if sec.get("callout"):
            lines.extend([f"> {sec['callout']}", ""])
        for b in sec.get("bullets", []):
            lines.append(f"- {b}")
        if sec.get("bullets"):
            lines.append("")
        if sec.get("table"):
            tbl = sec["table"]
            headers = tbl["headers"]
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("|" + "|".join(["---"] * len(headers)) + "|")
            for row in tbl["rows"]:
                cells = row["cells"] if isinstance(row, dict) else row
                lines.append("| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |")
            lines.append("")
        for sub in sec.get("subsections", []):
            lines.extend([f"### {sub['heading']}", ""])
            for para in sub.get("paragraphs", []):
                lines.extend([para, ""])
            for b in sub.get("bullets", []):
                lines.append(f"- {b}")
            if sub.get("bullets"):
                lines.append("")

    if p.get("sources"):
        lines.extend([f"## Botanical References (Reviewed {modified})", ""])
        for s in p["sources"]:
            note = f" ({s['note']})" if s.get("note") else ""
            lines.append(f"- [{s['label']}]({s['url']}){note}")
        lines.append("")

    if p.get("faqs"):
        lines.extend(["## Frequently Asked Questions", ""])
        for faq in p["faqs"]:
            lines.extend([f"### {faq['q']}", "", faq["a"], ""])

    return (
        "\n".join(lines)
        .strip()
        .replace("{{IOS_STORE_URL}}", product["install_url"])
        .replace("{{ANDROID_STORE_URL}}", product["play_store_url"])
        + "\n"
    )


def render_blog_hub(all_posts: List[Dict[str, Any]], product: Dict[str, Any]) -> str:
    base_url = product["site_url"]
    ct = "blog_hub"
    canonical = f"{base_url}/blog/"
    og_image = f"{base_url}/assets/og.jpg"
    hub_title = "Pereska Blog | Cactus Diagnosis, ID & Grower Notes"
    hub_desc = (
        "Practical cactus & succulent diagnosis, lookalike ID, pest rescue, and rarity notes "
        "written for real growers by the Pereska Botanical Desk."
    )

    ld_json = guides_mod.safe_json_ld(
        {
            "@context": "https://schema.org",
            "@type": "Blog",
            "name": hub_title,
            "description": hub_desc,
            "url": canonical,
            "publisher": {
                "@type": "Organization",
                "name": product["publisher_name"],
                "url": product["publisher_url"],
            },
            "blogPost": [
                {
                    "@type": "BlogPosting",
                    "headline": p["title"],
                    "url": f"{base_url}/blog/{p['slug']}/",
                    "datePublished": p["date_published"],
                    "dateModified": p.get("date_modified", p["date_published"]),
                }
                for p in all_posts
            ],
        }
    )

    categories: List[str] = []
    for p in all_posts:
        cat = p.get("category", "Cactus Care")
        if cat not in categories:
            categories.append(cat)

    filter_btns = ['<button type="button" class="filter-btn active" data-cat="all">All Posts</button>']
    for cat in categories:
        filter_btns.append(
            f'<button type="button" class="filter-btn" data-cat="{html.escape(cat)}">{html.escape(cat)}</button>'
        )

    featured_html = ""
    grid_posts = all_posts
    if all_posts:
        feat = all_posts[0]
        grid_posts = all_posts[1:]
        stakes_preview = feat.get("stakes_hook") or feat["card_summary"]
        featured_html = (
            f'<a class="featured-post" href="/blog/{feat["slug"]}/" data-cat="{html.escape(feat.get("category", "Cactus Care"))}">'
            f'<div><span class="tag">Latest · {html.escape(feat.get("category", "Cactus Care"))}</span>'
            f'<h2>{html.escape(feat["title"])}</h2>'
            f'<p>{html.escape(feat["card_summary"])}</p>'
            f'<div class="featured-meta"><span>{html.escape(feat["date_published"])}</span>'
            f'<span>{html.escape(guides_mod.compute_read_time(feat))}</span></div></div>'
            f'<div class="featured-side"><div><div class="kicker">Why It Matters</div>'
            f'<p>{html.escape(stakes_preview[:220])}{"..." if len(stakes_preview) > 220 else ""}</p></div>'
            f'<div class="read-link">Read full breakdown &rarr;</div></div></a>'
        )

    cards_html = "".join(
        f'<a class="card blog-card" href="/blog/{p["slug"]}/" data-cat="{html.escape(p.get("category", "Cactus Care"))}">'
        f'<span class="tag">{html.escape(p.get("category", "Cactus Care"))}</span>'
        f'<h3>{html.escape(p["title"])}</h3>'
        f'<p>{html.escape(p["card_summary"])}</p>'
        f'<div class="card-meta"><span>{html.escape(p["date_published"])}</span>'
        f'<span>{html.escape(guides_mod.compute_read_time(p))}</span></div></a>'
        for p in grid_posts
    )

    empty_notice = ""
    if not all_posts:
        empty_notice = (
            '<div class="disclosure"><strong>First issue in production:</strong> '
            'Our botanical desk is publishing data-backed cactus diagnosis and species notes shortly. '
            'In the meantime, browse our <a href="/guides/">8 core Field Guides</a> or try our '
            '<a href="/#tools">Soil Grit Calculator &amp; Rot vs. Corking Checker</a>.</div>'
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(hub_title)}</title>
<meta name="description" content="{html.escape(hub_desc)}">
<meta name="theme-color" content="#071C12">
<meta name="apple-itunes-app" content="app-id={product['app_id']}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" type="application/rss+xml" title="Pereska Blog RSS" href="{base_url}/blog/feed.xml">
<link rel="icon" type="image/png" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Pereska">
<meta property="og:title" content="{html.escape(hub_title)}">
<meta property="og:description" content="{html.escape(hub_desc)}">
<meta property="og:image" content="{html.escape(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(hub_title)}">
<meta name="twitter:description" content="{html.escape(hub_desc)}">
<meta name="twitter:image" content="{html.escape(og_image)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400;1,600&display=swap" rel="stylesheet">
<script type="application/ld+json">
{ld_json}
</script>
<style>{guides_mod.SHARED_CSS}{BLOG_EXTRA_CSS}</style>
</head>
<body>
{guides_mod.render_nav(product, ct)}
<section class="hero">
  <div class="wrap">
    <div class="eyebrow">Pereska Botanical Journal</div>
    <h1>Field Notes for <em>Cactus Growers</em></h1>
    <p class="lead">Straightforward diagnostics, lookalike breakdowns, and real rescue playbooks backed by horticultural evidence, zero fluff, and honest uncertainty notes.</p>
    <a class="rss-link" href="/blog/feed.xml">Subscribe via RSS &rarr;</a>
  </div>
</section>
<main class="article-body">
  <div class="wrap">
    {empty_notice}
    {f'<div class="blog-filters" id="blogFilters">{"".join(filter_btns)}</div>' if len(categories) > 1 else ''}
    {featured_html}
    {f'<div class="cards" id="blogGrid">{cards_html}</div>' if cards_html else ''}
    {guides_mod.render_cta_box(product, ct, "Diagnose spots & identify 2,000+ cacti with Pereska", "Compare up to 3 photos in Cactus Doctor, check rarity & retail value, and track dryness-first care on iOS, iPadOS & Android.")}
  </div>
</main>
{guides_mod.render_footer(product, ct)}
<script>
(function(){{
  var bar = document.getElementById("blogFilters");
  if (!bar) return;
  bar.querySelectorAll("button").forEach(function(btn){{
    btn.addEventListener("click", function(){{
      var cat = btn.getAttribute("data-cat");
      bar.querySelectorAll("button").forEach(function(b){{ b.classList.toggle("active", b === btn); }});
      document.querySelectorAll(".featured-post, .blog-card").forEach(function(el){{
        el.style.display = (cat === "all" || el.getAttribute("data-cat") === cat) ? "" : "none";
      }});
    }});
  }});
}})();
</script>
</body>
</html>
"""


def write_rss_feed(all_posts: List[Dict[str, Any]], product: Dict[str, Any]) -> None:
    base_url = product["site_url"]
    now_rfc = format_datetime(datetime.now(timezone.utc))
    items: List[str] = []
    for p in all_posts[:30]:
        dt = datetime.strptime(p["date_published"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        link = f"{base_url}/blog/{p['slug']}/"
        items.append(
            "    <item>\n"
            f"      <title>{html.escape(p['title'])}</title>\n"
            f"      <link>{link}</link>\n"
            f"      <guid isPermaLink=\"true\">{link}</guid>\n"
            f"      <pubDate>{format_datetime(dt)}</pubDate>\n"
            f"      <category>{html.escape(p.get('category', 'Cactus Care'))}</category>\n"
            f"      <description>{html.escape(p['description'])}</description>\n"
            "    </item>"
        )
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        "    <title>Pereska Blog — Cactus Diagnosis, ID &amp; Grower Notes</title>\n"
        f"    <link>{base_url}/blog/</link>\n"
        f'    <atom:link href="{base_url}/blog/feed.xml" rel="self" type="application/rss+xml"/>\n'
        "    <description>Practical cactus &amp; succulent diagnosis, lookalike ID, and care playbooks from Pereska.</description>\n"
        "    <language>en-us</language>\n"
        f"    <lastBuildDate>{now_rfc}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )
    (BLOG_SITE_DIR / "feed.xml").write_text(rss, encoding="utf-8")


def clean_stale_blog_outputs(valid_slugs: set[str]) -> None:
    if not BLOG_SITE_DIR.exists():
        return
    for entry in BLOG_SITE_DIR.iterdir():
        if entry.is_dir() and entry.name not in valid_slugs:
            shutil.rmtree(entry)
            print(f"Removed stale blog dir: /blog/{entry.name}/")
        elif entry.is_file() and entry.suffix == ".md" and entry.stem not in valid_slugs:
            entry.unlink()
            print(f"Removed stale blog markdown: /blog/{entry.name}")


def write_unified_seo_files(
    all_guides: List[Dict[str, Any]],
    all_posts: List[Dict[str, Any]],
    product: Dict[str, Any],
) -> None:
    base_url = product["site_url"]
    home_lastmod = product["homepage_lastmod"]
    guide_lastmod = max(
        (g.get("date_modified", g["date_published"]) for g in all_guides), default=home_lastmod
    )
    blog_lastmod = max(
        (p.get("date_modified", p["date_published"]) for p in all_posts), default=home_lastmod
    )

    # 1. Unified sitemap.xml
    urls = [
        f"  <url><loc>{base_url}/</loc><lastmod>{home_lastmod}</lastmod></url>",
        f"  <url><loc>{base_url}/guides/</loc><lastmod>{guide_lastmod}</lastmod></url>",
        f"  <url><loc>{base_url}/blog/</loc><lastmod>{blog_lastmod}</lastmod></url>",
    ]
    for g in all_guides:
        mod = g.get("date_modified", g["date_published"])
        urls.append(f"  <url><loc>{base_url}/guides/{g['slug']}/</loc><lastmod>{mod}</lastmod></url>")
    for p in all_posts:
        mod = p.get("date_modified", p["date_published"])
        urls.append(f"  <url><loc>{base_url}/blog/{p['slug']}/</loc><lastmod>{mod}</lastmod></url>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    (SITE_DIR / "sitemap.xml").write_text(xml, encoding="utf-8")

    # 2. Unified _headers (with canonical Link headers for both /guides/*.md and /blog/*.md)
    hlines = [
        "/assets/*",
        "  Cache-Control: public, max-age=604800",
        "/*",
        "  X-Content-Type-Options: nosniff",
        "  Referrer-Policy: strict-origin-when-cross-origin",
        "/llms.txt",
        "  Content-Type: text/plain; charset=utf-8",
        "/llms-full.txt",
        "  Content-Type: text/plain; charset=utf-8",
        "/blog/feed.xml",
        "  Content-Type: application/rss+xml; charset=utf-8",
    ]
    indexnow_key = product.get("indexnow_key", "").strip()
    if indexnow_key:
        hlines.extend([
            f"/{indexnow_key}.txt",
            "  Content-Type: text/plain; charset=utf-8",
        ])
    for g in all_guides:
        s = g["slug"]
        hlines.extend([
            f"/guides/{s}.md",
            f'  Link: <{base_url}/guides/{s}/>; rel="canonical"',
            "  Content-Type: text/markdown; charset=utf-8",
        ])
    for p in all_posts:
        s = p["slug"]
        hlines.extend([
            f"/blog/{s}.md",
            f'  Link: <{base_url}/blog/{s}/>; rel="canonical"',
            "  Content-Type: text/markdown; charset=utf-8",
        ])
    (SITE_DIR / "_headers").write_text("\n".join(hlines) + "\n", encoding="utf-8")

    # 3. Unified llms.txt + llms-full.txt
    as_of = product["verified_as_of"]
    pr = product["pricing"]
    guide_lines = "\n".join(
        f"- [{g['title']}]({base_url}/guides/{g['slug']}/): {g['card_summary']} (Markdown: {base_url}/guides/{g['slug']}.md)"
        for g in all_guides
    )
    blog_lines = "\n".join(
        f"- [{p['title']}]({base_url}/blog/{p['slug']}/): {p['card_summary']} (Markdown: {base_url}/blog/{p['slug']}.md)"
        for p in all_posts
    )

    llms_txt = f"""# {product['name']}

> {product['tagline']} {product['botanical_origin']} {product['species_scope']} {product['accuracy_statement']}

Specifications verified as of {as_of}:

- Publisher: {product['publisher_name']} ({product['publisher_url']})
- Platforms: {product['operating_system']}
- iOS App Store: {product['install_url']} (App ID {product['app_id']})
- Google Play: {product['play_store_url']} (Package {product['android_package']})
- Free tier: {pr['free_tier_summary']}
- Pereska Pro: {pr['pro_summary']}
- Privacy & data ownership: {" ".join(product['privacy_highlights'])}
- Honest limitations: {" ".join(product['limitations'])}

## Official Pages & Free Web Tools
- [Pereska Homepage]({base_url}/): Product showcase, interactive Cactus Soil Grit Calculator, interactive Rot vs. Corking 3-Step Triage Checker, pricing, and FAQ.
- [Pereska Blog]({base_url}/blog/): Ongoing cactus diagnosis, lookalike ID, and grower field notes (RSS: {base_url}/blog/feed.xml).
- [Guides Index]({base_url}/guides/): Core botanical field library for cactus growers.
- [Full Reference (llms-full.txt)]({base_url}/llms-full.txt): Complete product reference and full Markdown archive of all {len(all_guides)} guides and {len(all_posts)} blog posts.
- [Privacy Policy]({product['privacy_url']}): Official privacy policy from {product['publisher_name']}.
- [Terms of Service]({product['terms_url']}): Official terms of service from {product['publisher_name']}.

## Botanical Guides
{guide_lines}
"""
    if all_posts:
        llms_txt += f"\n## Blog Posts\n{blog_lines}\n"

    (SITE_DIR / "llms.txt").write_text(llms_txt, encoding="utf-8")

    full_sections = [
        llms_txt.strip(),
        "",
        "---",
        "",
        f"## Complete Botanical Guide Archive (Reviewed {as_of})",
        "",
    ]
    for g in all_guides:
        full_sections.extend([guides_mod.render_guide_markdown(g, product).strip(), "", "---", ""])
    if all_posts:
        full_sections.extend([f"## Complete Blog Archive (Reviewed {as_of})", ""])
        for p in all_posts:
            full_sections.extend([render_blog_markdown(p, product).strip(), "", "---", ""])
    (SITE_DIR / "llms-full.txt").write_text("\n".join(full_sections).strip() + "\n", encoding="utf-8")


def sync_homepage_blog(all_posts: List[Dict[str, Any]]) -> None:
    index_path = SITE_DIR / "index.html"
    if not index_path.exists():
        return
    html_text = index_path.read_text(encoding="utf-8")
    start_marker = "<!-- BLOG:START -->"
    end_marker = "<!-- BLOG:END -->"
    if start_marker not in html_text or end_marker not in html_text:
        return
    cards = "\n".join(
        f'      <a class="guide-card" href="/blog/{p["slug"]}/">'
        f'<span class="gtag">{html.escape(p.get("category", "Blog"))} &middot; {html.escape(p["date_published"])}</span>'
        f'<h3>{html.escape(p["title"])}</h3>'
        f'<p>{html.escape(p["card_summary"])}</p></a>'
        for p in all_posts[:3]
    )
    block = f'{start_marker}\n    <div class="guide-grid">\n{cards}\n    </div>\n    {end_marker}'
    pattern = re.compile(re.escape(start_marker) + r".*?" + re.escape(end_marker), re.S)
    updated = pattern.sub(block, html_text, count=1)
    index_path.write_text(updated, encoding="utf-8")


def main() -> int:
    BLOG_CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    BLOG_SITE_DIR.mkdir(parents=True, exist_ok=True)

    product = guides_mod.load_product()
    guide_files = sorted(GUIDES_CONTENT_DIR.glob("*.json"))
    all_guides = [json.loads(p.read_text(encoding="utf-8")) for p in guide_files]
    all_guides.sort(key=lambda g: (g.get("order", 99), g.get("date_published", "")))

    post_files = sorted(BLOG_CONTENT_DIR.glob("*.json"))
    all_posts = [json.loads(p.read_text(encoding="utf-8")) for p in post_files]
    all_posts.sort(key=lambda p: (p.get("date_published", ""), p.get("slug", "")), reverse=True)

    validate_posts(all_posts, {g["slug"] for g in all_guides})
    clean_stale_blog_outputs({p["slug"] for p in all_posts})

    for p in all_posts:
        out_dir = BLOG_SITE_DIR / p["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "index.html").write_text(
            render_blog_post_html(p, all_posts, all_guides, product), encoding="utf-8"
        )
        (BLOG_SITE_DIR / f"{p['slug']}.md").write_text(
            render_blog_markdown(p, product), encoding="utf-8"
        )
        print(f"Built /blog/{p['slug']}/index.html + .md ({guides_mod.compute_read_time(p)})")

    (BLOG_SITE_DIR / "index.html").write_text(
        render_blog_hub(all_posts, product), encoding="utf-8"
    )
    write_rss_feed(all_posts, product)
    write_unified_seo_files(all_guides, all_posts, product)
    sync_homepage_blog(all_posts)
    print(f"Built /blog/index.html ({len(all_posts)} posts), feed.xml, homepage blog preview, unified sitemap/llms/_headers")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
