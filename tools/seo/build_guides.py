#!/usr/bin/env python3
"""
Zero-dependency static SEO + GEO (Generative Engine Optimization) builder for pereska.app.

Reads:
  - content/product.json           (single source of truth for Pereska specifications)
  - content/guides/*.json          (structured botanical guide sources)

Generates:
  - site/guides/<slug>/index.html  (styled botanical articles with validated Article,
                                    BreadcrumbList, FAQPage, and MobileApplication JSON-LD)
  - site/guides/<slug>.md          (clean Markdown companion for AI crawlers & direct reading)
  - site/guides/index.html         (Guide hub with CollectionPage JSON-LD and OG/Twitter metadata)
  - site/sitemap.xml               (clean XML sitemap with accurate lastmod dates)
  - site/llms.txt                  (llmstxt.org-compliant directory)
  - site/llms-full.txt             (complete sourced botanical reference & full guide archive)
  - site/_headers                  (cache, security, and Markdown canonical headers)
  - Syncs featured guides block inside site/index.html (<!-- GUIDES:START --> .. <!-- GUIDES:END -->)

Note: site/robots.txt and site/_redirects are managed intentionally as standalone files and are
NOT overwritten during routine content builds.

Run anytime after adding or editing a guide:
    python3 tools/seo/build_guides.py
"""

from __future__ import annotations

import html
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[2]
CONTENT_DIR = ROOT / "content" / "guides"
PRODUCT_PATH = ROOT / "content" / "product.json"
SITE_DIR = ROOT / "site"
GUIDES_DIR = SITE_DIR / "guides"

IMAGE_DIMENSIONS: Dict[str, Tuple[int, int]] = {
    "/assets/og.jpg": (1200, 630),
    "/assets/logo-light-256.jpg": (256, 256),
    "/assets/logo-light-256.png": (256, 256),
    "/assets/logo-light-512.png": (512, 512),
    "/assets/logo-dark-256.jpg": (256, 256),
    "/assets/logo-dark-256.png": (256, 256),
    "/assets/logo-dark-512.png": (512, 512),
}

APPLE_SVG = (
    '<svg viewBox="0 0 384 512" fill="currentColor" aria-hidden="true">'
    '<path d="M318.7 268.7c-.2-36.7 16.4-64.4 50-84.8-18.8-26.9-47.2-41.7-84.7-44.6'
    '-35.5-2.8-74.3 20.7-88.5 20.7-15 0-49.4-19.7-76.4-19.7C63.3 141.2 4 184.8 4 273.5'
    'q0 39.3 14.4 81.2c12.8 36.7 59 126.7 107.2 125.2 25.2-.6 43-17.9 75.8-17.9'
    ' 31.8 0 48.3 17.9 76.4 17.9 48.6-.7 90.4-82.5 102.6-119.3-65.2-30.7-61.7-90-61.7-91.9z'
    'm-56.6-164.2c27.3-32.4 24.8-61.9 24-72.5-24.1 1.4-52 16.4-67.9 34.9'
    '-17.5 19.8-27.8 44.3-25.6 71.9 26.1 2 49.9-11.4 69.5-34.3z"/></svg>'
)

PLAY_SVG = (
    '<svg viewBox="0 0 512 512" fill="currentColor" aria-hidden="true">'
    '<path d="M325.3 234.3L104.6 13l280.8 161.2-60.1 60.1zM47 0C34 6.8 25.3 19.2 25.3 35.3v441.3'
    'c0 16.1 8.7 28.5 21.7 35.3l256.6-256L47 0zm425.2 225.6l-58.9-34.1-65.7 64.5 65.7 64.5'
    ' 60.1-34.1c18-14.3 18-46.5-1.2-60.8zM104.6 499l280.8-161.2-60.1-60.1L104.6 499z"/></svg>'
)

SHARED_CSS = """
:root{
  --obsidian:#071C12;
  --obsidian-card:#0C2319;
  --obsidian-elev:#102A20;
  --emerald:#137A50;
  --emerald-2:#128A4E;
  --emerald-soft:#E9F5EF;
  --mint:#55D9A0;
  --canvas:#F8FAF9;
  --surface:#F1F6F3;
  --paper:#FFFFFF;
  --cta:#0E1612;
  --amber:#B5540A;
  --amber-soft:#FDF2E9;
  --terracotta:#C2402E;
  --terracotta-soft:#FCEEEB;
  --ink:#0F1814;
  --ink-2:#3C4D44;
  --muted:#5D6C64;
  --line:#DDE7E2;
  --radius:20px;
  --shadow:0 1px 2px rgba(7,28,18,.04),0 10px 28px rgba(7,28,18,.06);
  --sans:"Plus Jakarta Sans",-apple-system,BlinkMacSystemFont,"SF Pro Display","Segoe UI",sans-serif;
}
*{box-sizing:border-box}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{margin:0;font-family:var(--sans);color:var(--ink);background:var(--canvas);line-height:1.72;-webkit-font-smoothing:antialiased;overflow-x:clip}
img{max-width:100%;display:block}
a{color:var(--emerald)}
a:hover{color:var(--emerald-2)}
.wrap{width:100%;max-width:1120px;margin:0 auto;padding:0 24px}
.narrow{max-width:820px;margin:0 auto}
.eyebrow{display:inline-flex;align-items:center;gap:8px;font-size:11.5px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--mint);background:rgba(85,217,160,.12);border:1px solid rgba(85,217,160,.26);padding:5px 12px;border-radius:999px}

.nav{position:sticky;top:0;z-index:50;background:rgba(248,250,249,.86);backdrop-filter:saturate(180%) blur(18px);-webkit-backdrop-filter:saturate(180%) blur(18px);border-bottom:1px solid var(--line)}
.nav .wrap{display:flex;align-items:center;justify-content:space-between;height:68px}
.brand{display:flex;align-items:center;gap:10px;text-decoration:none;font-weight:800;font-size:21px;color:var(--ink);letter-spacing:-.03em}
.brand img{width:34px;height:34px;border-radius:9px}
.nav-links{display:flex;align-items:center;gap:24px}
.nav-links a{text-decoration:none;font-weight:600;font-size:14.5px;color:var(--ink)}
.nav-links a:not(.btn):hover{color:var(--emerald)}
.nav-links a.btn{color:#fff}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:10px 18px;border-radius:13px;font-weight:600;font-size:14.5px;text-decoration:none;transition:transform .15s,box-shadow .15s,background .15s}
.btn-primary{background:var(--cta);color:#fff;box-shadow:0 4px 14px rgba(14,22,18,.18)}
.btn-primary:hover{background:#182620;color:#fff;transform:translateY(-1px)}

.hero{position:relative;overflow:hidden;color:#F4F9F6;background:
  radial-gradient(760px 440px at 88% 12%,rgba(85,217,160,.15),transparent 62%),
  radial-gradient(680px 480px at 12% 96%,rgba(19,122,80,.28),transparent 62%),
  var(--obsidian);padding:56px 0 64px;border-bottom:1px solid rgba(85,217,160,.14)}
.crumbs{display:flex;flex-wrap:wrap;gap:8px;font-size:13.5px;color:rgba(244,249,246,.62);margin-bottom:18px}
.crumbs a{color:rgba(244,249,246,.82);text-decoration:none}
.crumbs a:hover{color:#fff;text-decoration:underline}
.hero h1{font-size:clamp(32px,4.4vw,50px);line-height:1.08;margin:16px 0 16px;font-weight:800;letter-spacing:-.035em;color:#fff}
.hero h1 em{font-style:normal;color:var(--mint)}
.hero p.lead{color:rgba(244,249,246,.80);font-size:18px;max-width:740px;margin:0 0 22px;line-height:1.6}
.meta-row{display:flex;flex-wrap:wrap;gap:10px 22px;font-size:13.5px;color:rgba(244,249,246,.66);font-weight:600}

.article-body{padding:48px 0 76px}
.disclosure{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:15px 18px;margin:0 0 24px;font-size:14px;color:var(--muted);line-height:1.6}
.disclosure strong{color:var(--ink)}
.tldr{background:var(--paper);border:1px solid var(--line);border-left:4px solid var(--emerald);border-radius:18px;padding:24px 26px;margin:0 0 38px;box-shadow:var(--shadow)}
.tldr-label{font-size:11.5px;font-weight:800;letter-spacing:.11em;text-transform:uppercase;color:var(--emerald);margin-bottom:8px}
.tldr p{margin:0;color:var(--ink);font-size:16.5px;font-weight:600}
.tldr ul{margin:12px 0 0;padding-left:20px;color:var(--ink-2)}
.tldr li{margin:6px 0}

h2{font-size:clamp(24px,3vw,32px);line-height:1.2;margin:46px 0 14px;font-weight:800;letter-spacing:-.025em;color:var(--ink)}
h3{font-size:20px;line-height:1.3;margin:28px 0 10px;font-weight:700;letter-spacing:-.015em;color:var(--ink)}
p{margin:0 0 16px;color:var(--ink-2);font-size:16.5px}
ul,ol{margin:0 0 22px;padding-left:22px;color:var(--ink-2);font-size:16.5px}
li{margin:7px 0}
li strong{color:var(--ink)}
em{font-style:italic}

.callout{background:var(--amber-soft);border:1px solid rgba(181,84,10,.24);border-left:4px solid var(--amber);border-radius:14px;padding:16px 20px;margin:24px 0;font-size:15.5px;color:#522706}
.callout strong{color:#3A1B03}

.table-wrap{overflow-x:auto;margin:24px 0 34px;border:1px solid var(--line);border-radius:18px;background:var(--paper);box-shadow:var(--shadow)}
table{width:100%;border-collapse:collapse;font-size:14.5px;text-align:left}
th{background:var(--surface);color:var(--ink);font-weight:700;padding:13px 15px;border-bottom:1px solid var(--line);white-space:nowrap}
td{padding:12px 15px;border-bottom:1px solid var(--line);color:var(--ink-2);vertical-align:top}
tr:last-child td{border-bottom:none}

.inline-cta{display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:20px;margin:38px 0;padding:28px;border-radius:22px;color:#F4F9F6;background:
  radial-gradient(460px 240px at 14% 12%,rgba(85,217,160,.18),transparent 70%),
  radial-gradient(460px 240px at 88% 88%,rgba(19,122,80,.28),transparent 70%),
  var(--obsidian);border:1px solid rgba(85,217,160,.2);box-shadow:0 20px 48px rgba(7,28,18,.22)}
.inline-cta-left{display:flex;align-items:center;gap:16px;flex:1;min-width:240px}
.inline-cta-left img{width:54px;height:54px;border-radius:14px;flex:none;box-shadow:0 6px 18px rgba(0,0,0,.3)}
.inline-cta .cta-kicker{font-size:11px;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--mint);margin-bottom:4px}
.inline-cta h3{margin:0 0 4px;color:#fff;font-size:22px;font-weight:800;letter-spacing:-.02em}
.inline-cta p{margin:0;color:rgba(244,249,246,.78);font-size:15px}
.store-btns{display:flex;flex-wrap:wrap;gap:10px}
.store-btn{display:inline-flex;align-items:center;gap:9px;background:#0B1E14;color:#fff;border:1.5px solid rgba(85,217,160,.36);border-radius:13px;padding:9px 16px;text-decoration:none;flex:none;transition:transform .15s,border-color .15s,background .15s}
.store-btn:hover{transform:translateY(-1px);border-color:var(--mint);background:#102A20;color:#fff}
.store-btn svg{width:20px;height:22px;flex:none}
.store-btn small{display:block;font-size:10px;font-weight:600;line-height:1.1;opacity:.82}
.store-btn b{display:block;font-size:15.5px;font-weight:700;line-height:1.1}

.sources{background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:22px 24px;margin:34px 0}
.sources h2{margin:0 0 12px;font-size:21px}
.sources ul{margin:0;padding-left:20px;font-size:15px}
.sources li{margin:6px 0}

.faq-list{display:grid;gap:12px;margin:18px 0 36px}
details{background:var(--paper);border:1px solid var(--line);border-radius:16px;padding:0 22px}
summary{cursor:pointer;list-style:none;display:flex;justify-content:space-between;align-items:center;gap:14px;padding:18px 0;font-weight:700;font-size:16.5px;color:var(--ink)}
summary::-webkit-details-marker{display:none}
summary::after{content:"+";font-size:20px;font-weight:700;color:var(--emerald)}
details[open] summary::after{content:"-"}
details p{margin:0 0 18px;font-size:15.5px}

.related{background:var(--surface);padding:58px 0;border-top:1px solid var(--line)}
.related h2{margin:0 0 24px;font-size:26px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:20px}
.card{display:flex;flex-direction:column;background:var(--paper);border:1px solid var(--line);border-radius:18px;padding:24px;text-decoration:none;box-shadow:var(--shadow);transition:transform .16s,border-color .16s}
.card:hover{transform:translateY(-3px);border-color:var(--emerald)}
.card .tag{font-size:11.5px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:var(--emerald);margin-bottom:8px}
.card h3{margin:0 0 8px;font-size:19.5px;line-height:1.25;font-weight:700;color:var(--ink)}
.card p{margin:0;font-size:14.5px;color:var(--muted)}

footer{background:var(--obsidian);color:rgba(244,249,246,.72);padding:48px 0 36px;font-size:14.5px;border-top:1px solid rgba(85,217,160,.14)}
footer a{color:rgba(244,249,246,.84);text-decoration:none}
footer a:hover{color:var(--mint)}
.foot-row{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:18px}
.foot-links{display:flex;flex-wrap:wrap;gap:18px}

@media (max-width:720px){
  .nav-links a:not(.btn):not(.keep){display:none}
  .hero{padding:40px 0 48px}
  .article-body{padding:36px 0 56px}
  .inline-cta{padding:22px 20px}
}
"""


def load_product() -> Dict[str, Any]:
    return json.loads(PRODUCT_PATH.read_text(encoding="utf-8"))


def ios_store_url(product: Dict[str, Any], ct: str) -> str:
    return (
        f"https://apps.apple.com/app/apple-store/id{product['app_id']}"
        f"?pt={product['apple_pt']}&ct={ct}&mt=8"
    )


def play_store_url(product: Dict[str, Any], ct: str) -> str:
    return (
        f"{product['play_store_url']}&referrer=utm_source%3Dpereska_web%26utm_campaign%3D{ct}"
    )


def safe_json_ld(obj: Any) -> str:
    raw = json.dumps(obj, ensure_ascii=False, indent=2)
    return raw.replace("</", "<\\/")


def render_inline(text: str, ios_url: str = "", android_url: str = "") -> str:
    """Allow safe bold (**text**), italic (*text*), and inline links ([label](url)) while escaping raw HTML."""
    if ios_url:
        text = text.replace("{{IOS_STORE_URL}}", ios_url)
    if android_url:
        text = text.replace("{{ANDROID_STORE_URL}}", android_url)
    escaped = html.escape(text)
    escaped = re.sub(
        r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]+)\)",
        lambda m: f'<a href="{m.group(2)}"'
        + (' target="_blank" rel="noopener"' if m.group(2).startswith("http") else "")
        + f">{m.group(1)}</a>",
        escaped,
    )
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    return escaped


def strip_markdown(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    text = text.replace("**", "").replace("*", "")
    return text


def collect_guide_plain_text(g: Dict[str, Any]) -> str:
    chunks: List[str] = [
        g.get("title", ""),
        g.get("subtitle", ""),
        g.get("disclosure", ""),
        g.get("tldr", ""),
        *g.get("tldr_bullets", []),
    ]
    for sec in g.get("sections", []):
        chunks.append(sec.get("heading", ""))
        chunks.extend(sec.get("paragraphs", []))
        chunks.extend(sec.get("bullets", []))
        if sec.get("callout"):
            chunks.append(sec["callout"])
        if sec.get("table"):
            chunks.extend(sec["table"].get("headers", []))
            for row in sec["table"].get("rows", []):
                cells = row["cells"] if isinstance(row, dict) else row
                chunks.extend(str(c) for c in cells)
        for sub in sec.get("subsections", []):
            chunks.append(sub.get("heading", ""))
            chunks.extend(sub.get("paragraphs", []))
            chunks.extend(sub.get("bullets", []))
    for faq in g.get("faqs", []):
        chunks.append(faq.get("q", ""))
        chunks.append(faq.get("a", ""))
    return "\n".join(strip_markdown(c) for c in chunks if c)


def compute_read_time(g: Dict[str, Any]) -> str:
    words = len(re.findall(r"\b\w+\b", collect_guide_plain_text(g)))
    minutes = max(3, round(words / 210))
    return f"{minutes} min read"


def validate_iso_date(date_str: str, label: str) -> None:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError as exc:
        raise ValueError(f"Invalid ISO date for {label}: {date_str!r}") from exc


def validate_guides(all_guides: List[Dict[str, Any]], product: Dict[str, Any]) -> None:
    seen_slugs: set[str] = set()
    for g in all_guides:
        slug = g["slug"]
        if slug in seen_slugs:
            raise ValueError(f"Duplicate guide slug: {slug}")
        seen_slugs.add(slug)

        validate_iso_date(g["date_published"], f"{slug}.date_published")
        validate_iso_date(g.get("date_modified", g["date_published"]), f"{slug}.date_modified")

        if len(g["meta_title"]) > 60:
            raise ValueError(
                f"{slug}: meta_title too long ({len(g['meta_title'])} > 60): {g['meta_title']!r}"
            )
        if len(g["description"]) > 155:
            raise ValueError(
                f"{slug}: description too long ({len(g['description'])} > 155): {g['description']!r}"
            )

        raw_blob = json.dumps(g, ensure_ascii=False)
        if "\u2014" in raw_blob:
            raise ValueError(f"{slug}: contains forbidden em-dash (U+2014)")

        if not g.get("disclosure"):
            raise ValueError(f"{slug}: missing explicit upfront disclosure field")
        if not g.get("faqs"):
            raise ValueError(f"{slug}: missing faqs for FAQPage schema")

        og_rel = g.get("og_image_path", "/assets/og.jpg")
        if og_rel not in IMAGE_DIMENSIONS or not (SITE_DIR / og_rel.lstrip("/")).exists():
            raise ValueError(f"{slug}: missing/unknown og_image_path {og_rel}")

    if "\u2014" in json.dumps(product, ensure_ascii=False):
        raise ValueError("content/product.json contains forbidden em-dash (U+2014)")


def render_cta_box(product: Dict[str, Any], ct: str, title: str, subtitle: str) -> str:
    ios_u = html.escape(ios_store_url(product, ct))
    play_u = html.escape(play_store_url(product, ct))
    return (
        '<aside class="inline-cta">'
        '<div class="inline-cta-left">'
        '<img src="/assets/logo-dark-256.jpg" alt="Pereska app icon" width="54" height="54" loading="lazy">'
        f'<div><div class="cta-kicker">Pereska 2.0 · Cactus AI &amp; Doctor</div>'
        f'<h3>{html.escape(title)}</h3><p>{html.escape(subtitle)}</p></div>'
        '</div>'
        '<div class="store-btns">'
        f'<a class="store-btn" href="{ios_u}" aria-label="Download Pereska on the App Store">'
        f'{APPLE_SVG}<span><small>Download on the</small><b>App Store</b></span></a>'
        f'<a class="store-btn" href="{play_u}" aria-label="Get Pereska on Google Play">'
        f'{PLAY_SVG}<span><small>Get it on</small><b>Google Play</b></span></a>'
        '</div>'
        '</aside>'
    )


def render_nav(product: Dict[str, Any], ct: str) -> str:
    url = html.escape(ios_store_url(product, ct))
    return (
        '<header class="nav"><div class="wrap">'
        '<a class="brand" href="/" aria-label="Pereska home">'
        '<img src="/assets/logo-mark-256.png" alt="" width="34" height="34">Pereska</a>'
        '<nav class="nav-links">'
        '<a href="/#features">Features</a>'
        '<a href="/#screens">App Tour</a>'
        '<a href="/#tools">Tools</a>'
        '<a href="/guides/" class="keep">Guides</a>'
        '<a href="/blog/" class="keep">Blog</a>'
        f'<a class="btn btn-primary" href="{url}">Get Pereska</a>'
        '</nav></div></header>'
    )


def render_footer(product: Dict[str, Any], ct: str) -> str:
    ios_u = html.escape(ios_store_url(product, ct))
    play_u = html.escape(play_store_url(product, ct))
    return (
        '<footer><div class="wrap"><div class="foot-row">'
        '<div><a class="brand" href="/" style="color:#F4F9F6">'
        '<img src="/assets/logo-mark-256.png" alt="" width="30" height="30" loading="lazy">Pereska</a>'
        f'<div style="margin-top:8px;font-size:13.5px">{html.escape(product["botanical_origin"])} &copy; 2026 {html.escape(product["publisher_name"])}.</div></div>'
        '<div class="foot-links">'
        '<a href="/">Home</a>'
        '<a href="/#tools">Calculators</a>'
        '<a href="/guides/">All Guides</a>'
        '<a href="/blog/">Blog</a>'
        f'<a href="{ios_u}">iOS App Store</a>'
        f'<a href="{play_u}">Google Play</a>'
        '<a href="/llms.txt">llms.txt</a>'
        f'<a href="{html.escape(product["privacy_url"])}" rel="noopener">Privacy</a>'
        f'<a href="{html.escape(product["terms_url"])}" rel="noopener">Terms</a>'
        f'<a href="{html.escape(product.get("help_url", "https://www.novarights.com/help"))}" rel="noopener">Help</a>'
        '</div></div>'
        '<p style="margin:16px 0 0;padding-top:14px;border-top:1px solid rgba(85,217,160,.12);font-size:12px;line-height:1.55;color:rgba(244,249,246,.52)">'
        'Apple and App Store are trademarks of Apple Inc. Google Play is a trademark of Google LLC. '
        f'Pereska is published independently by {html.escape(product["publisher_name"])}.'
        '</p></div></footer>'
    )


def render_guide_html(
    g: Dict[str, Any], all_guides: List[Dict[str, Any]], product: Dict[str, Any]
) -> str:
    base_url = product["site_url"]
    slug = g["slug"]
    ct = g.get("ct") or f"seo_{slug.replace('-', '_')[:28]}"
    canonical = f"{base_url}/guides/{slug}/"
    og_rel = g.get("og_image_path", "/assets/og.jpg")
    og_image = f"{base_url}{og_rel}"
    og_w, og_h = IMAGE_DIMENSIONS[og_rel]
    published = g["date_published"]
    modified = g.get("date_modified", published)
    read_time = compute_read_time(g)

    article_node: Dict[str, Any] = {
        "@type": "Article",
        "@id": f"{canonical}#article",
        "headline": g["title"],
        "description": g["description"],
        "image": {
            "@type": "ImageObject",
            "url": og_image,
            "width": og_w,
            "height": og_h,
        },
        "datePublished": published,
        "dateModified": modified,
        "author": {
            "@type": "Organization",
            "name": product["publisher_name"],
            "url": product["publisher_url"],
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
        "keywords": ", ".join(g.get("keywords", [])),
    }

    graph: List[Dict[str, Any]] = [
        article_node,
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Pereska", "item": f"{base_url}/"},
                {"@type": "ListItem", "position": 2, "name": "Guides", "item": f"{base_url}/guides/"},
                {"@type": "ListItem", "position": 3, "name": g["short_title"], "item": canonical},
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
                "description": (
                    "Free download with optional Pereska Pro subscription "
                    f"(${product['pricing']['pro_weekly_usd']}/week with {product['pricing']['pro_weekly_trial']} "
                    f"or ${product['pricing']['pro_annual_usd']}/year in the US)"
                ),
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
    ]

    if g.get("faqs"):
        graph.append(
            {
                "@type": "FAQPage",
                "@id": f"{canonical}#faq",
                "mainEntity": [
                    {
                        "@type": "Question",
                        "name": f["q"],
                        "acceptedAnswer": {
                            "@type": "Answer",
                            "text": strip_markdown(f["a"]),
                        },
                    }
                    for f in g["faqs"]
                ],
            }
        )

    ld_obj = {"@context": "https://schema.org", "@graph": graph}
    ld_json = safe_json_ld(ld_obj)
    json.loads(ld_json.replace("<\\/", "</"))

    ios_u = ios_store_url(product, ct)
    play_u = play_store_url(product, ct)

    disclosure_html = (
        '<aside class="disclosure" aria-label="Botanical editorial note">'
        f'<strong>Botanical editorial note:</strong> {render_inline(g["disclosure"], ios_u, play_u)}'
        "</aside>"
    )

    tldr_bullets = "".join(
        f"<li>{render_inline(b, ios_u, play_u)}</li>" for b in g.get("tldr_bullets", [])
    )
    tldr_html = (
        '<section class="tldr" aria-label="Quick answer">'
        '<div class="tldr-label">Quick Botanical Summary</div>'
        f'<p>{render_inline(g["tldr"], ios_u, play_u)}</p>'
        + (f"<ul>{tldr_bullets}</ul>" if tldr_bullets else "")
        + "</section>"
    )

    body_parts: List[str] = [disclosure_html, tldr_html]
    for sec in g.get("sections", []):
        if sec.get("heading"):
            body_parts.append(f'<h2>{render_inline(sec["heading"], ios_u, play_u)}</h2>')
        for p in sec.get("paragraphs", []):
            body_parts.append(f"<p>{render_inline(p, ios_u, play_u)}</p>")
        if sec.get("callout"):
            body_parts.append(f'<div class="callout">{render_inline(sec["callout"], ios_u, play_u)}</div>')
        if sec.get("bullets"):
            items = "".join(f"<li>{render_inline(b, ios_u, play_u)}</li>" for b in sec["bullets"])
            body_parts.append(f"<ul>{items}</ul>")
        if sec.get("table"):
            tbl = sec["table"]
            ths = "".join(f"<th>{html.escape(h)}</th>" for h in tbl["headers"])
            trs = []
            for row in tbl["rows"]:
                cells = row["cells"] if isinstance(row, dict) else row
                tds = "".join(f"<td>{render_inline(str(c), ios_u, play_u)}</td>" for c in cells)
                trs.append(f"<tr>{tds}</tr>")
            body_parts.append(
                f'<div class="table-wrap"><table><thead><tr>{ths}</tr></thead>'
                f'<tbody>{"".join(trs)}</tbody></table></div>'
            )
        if sec.get("subsections"):
            for sub in sec["subsections"]:
                body_parts.append(f'<h3>{render_inline(sub["heading"], ios_u, play_u)}</h3>')
                for p in sub.get("paragraphs", []):
                    body_parts.append(f"<p>{render_inline(p, ios_u, play_u)}</p>")
                if sub.get("bullets"):
                    items = "".join(f"<li>{render_inline(b, ios_u, play_u)}</li>" for b in sub["bullets"])
                    body_parts.append(f"<ul>{items}</ul>")
        if sec.get("cta"):
            body_parts.append(
                render_cta_box(
                    product,
                    ct,
                    sec["cta"]["title"],
                    sec["cta"]["subtitle"],
                )
            )

    if g.get("sources"):
        src_items = "".join(
            f'<li><a href="{html.escape(s["url"])}" target="_blank" rel="noopener">{html.escape(s["label"])}</a>'
            + (f' ({html.escape(s["note"])})' if s.get("note") else "")
            + "</li>"
            for s in g["sources"]
        )
        body_parts.append(
            f'<section class="sources" aria-label="References">'
            f'<h2>Botanical References &amp; Further Reading (Reviewed {html.escape(modified)})</h2>'
            f'<ul>{src_items}</ul></section>'
        )

    if g.get("faqs"):
        faq_items = "".join(
            f'<details{" open" if i == 0 else ""}><summary>{html.escape(f["q"])}</summary>'
            f'<p>{render_inline(f["a"], ios_u, play_u)}</p></details>'
            for i, f in enumerate(g["faqs"])
        )
        body_parts.append(f'<h2>Frequently Asked Questions</h2><div class="faq-list">{faq_items}</div>')

    if g.get("bottom_cta"):
        body_parts.append(
            render_cta_box(
                product,
                ct,
                g["bottom_cta"]["title"],
                g["bottom_cta"]["subtitle"],
            )
        )

    by_slug = {o["slug"]: o for o in all_guides if o["slug"] != slug}
    if g.get("related_slugs"):
        others = [by_slug[s] for s in g["related_slugs"] if s in by_slug]
    else:
        others = list(by_slug.values())[:3]

    related_cards = "".join(
        f'<a class="card" href="/guides/{o["slug"]}/">'
        f'<span class="tag">{html.escape(o.get("category", "Cactus Guide"))}</span>'
        f'<h3>{html.escape(o["short_title"])}</h3>'
        f'<p>{html.escape(o["card_summary"])}</p></a>'
        for o in others[:3]
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{html.escape(g["meta_title"])}</title>
<meta name="description" content="{html.escape(g["description"])}">
<meta name="theme-color" content="#071C12">
<meta name="apple-itunes-app" content="app-id={product['app_id']}">
<link rel="canonical" href="{canonical}">
<link rel="alternate" type="text/markdown" href="{base_url}/guides/{slug}.md">
<link rel="alternate" type="application/rss+xml" title="Pereska Blog RSS" href="{base_url}/blog/feed.xml">
<link rel="icon" type="image/png" href="/assets/favicon.png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="Pereska">
<meta property="og:title" content="{html.escape(g["title"])}">
<meta property="og:description" content="{html.escape(g["description"])}">
<meta property="og:image" content="{html.escape(og_image)}">
<meta property="og:image:width" content="{og_w}">
<meta property="og:image:height" content="{og_h}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(g["title"])}">
<meta name="twitter:description" content="{html.escape(g["description"])}">
<meta name="twitter:image" content="{html.escape(og_image)}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400;1,600&display=swap" rel="stylesheet">
<script type="application/ld+json">
{ld_json}
</script>
<style>{SHARED_CSS}</style>
</head>
<body>
{render_nav(product, ct)}
<section class="hero">
  <div class="wrap"><div class="narrow">
    <nav class="crumbs" aria-label="Breadcrumb">
      <a href="/">Pereska</a><span>/</span><a href="/guides/">Guides</a><span>/</span><span>{html.escape(g["short_title"])}</span>
    </nav>
    <div class="eyebrow">{html.escape(g.get("category", "Cactus Field Guide"))}</div>
    <h1>{html.escape(g["title"])}</h1>
    <p class="lead">{html.escape(g["subtitle"])}</p>
    <div class="meta-row">
      <span>Pereska Botanical Desk ({html.escape(product["publisher_name"])})</span>
      <span>Reviewed {html.escape(modified)}</span>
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
    <h2>More Cactus Field Guides</h2>
    <div class="cards">{related_cards}</div>
  </div>
</section>
{render_footer(product, ct)}
</body>
</html>
"""


def render_guide_markdown(g: Dict[str, Any], product: Dict[str, Any]) -> str:
    base_url = product["site_url"]
    slug = g["slug"]
    modified = g.get("date_modified", g["date_published"])
    lines: List[str] = [
        f"# {g['title']}",
        "",
        f"> {g['subtitle']}",
        "",
        f"- Canonical URL: {base_url}/guides/{slug}/",
        f"- Publisher: {product['publisher_name']} (makers of {product['name']})",
        f"- Reviewed as of: {modified}",
        "",
        f"**Botanical editorial note:** {g['disclosure']}",
        "",
        "## Quick Summary",
        "",
        g["tldr"],
        "",
    ]
    for b in g.get("tldr_bullets", []):
        lines.append(f"- {b}")
    if g.get("tldr_bullets"):
        lines.append("")

    for sec in g.get("sections", []):
        if sec.get("heading"):
            lines.append(f"## {sec['heading']}")
            lines.append("")
        for p in sec.get("paragraphs", []):
            lines.append(p)
            lines.append("")
        if sec.get("callout"):
            lines.append(f"> {sec['callout']}")
            lines.append("")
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
            lines.append(f"### {sub['heading']}")
            lines.append("")
            for p in sub.get("paragraphs", []):
                lines.append(p)
                lines.append("")
            for b in sub.get("bullets", []):
                lines.append(f"- {b}")
            if sub.get("bullets"):
                lines.append("")

    if g.get("sources"):
        lines.append(f"## References (Reviewed {modified})")
        lines.append("")
        for s in g["sources"]:
            note = f" ({s['note']})" if s.get("note") else ""
            lines.append(f"- [{s['label']}]({s['url']}){note}")
        lines.append("")

    if g.get("faqs"):
        lines.append("## Frequently Asked Questions")
        lines.append("")
        for faq in g["faqs"]:
            lines.append(f"### {faq['q']}")
            lines.append("")
            lines.append(faq["a"])
            lines.append("")

    return (
        "\n".join(lines)
        .strip()
        .replace("{{IOS_STORE_URL}}", product["install_url"])
        .replace("{{ANDROID_STORE_URL}}", product["play_store_url"])
        + "\n"
    )


def render_guides_hub(all_guides: List[Dict[str, Any]], product: Dict[str, Any]) -> str:
    base_url = product["site_url"]
    ct = "seo_guides_hub"
    canonical = f"{base_url}/guides/"
    og_image = f"{base_url}/assets/og.jpg"
    hub_title = "Cactus Identification & Care Guides | Pereska"
    hub_desc = (
        "Practical, non-fluff cactus field guides: rot vs. corking, Euphorbia lookalikes, "
        "etiolation PPFD targets, winter dormancy watering, soil grit ratios, and rescue care."
    )
    ld_json = safe_json_ld(
        {
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": hub_title,
            "description": hub_desc,
            "url": canonical,
            "publisher": {
                "@type": "Organization",
                "name": product["publisher_name"],
                "url": product["publisher_url"],
            },
            "mainEntity": {
                "@type": "ItemList",
                "numberOfItems": len(all_guides),
                "itemListElement": [
                    {
                        "@type": "ListItem",
                        "position": i + 1,
                        "url": f"{base_url}/guides/{g['slug']}/",
                        "name": g["title"],
                    }
                    for i, g in enumerate(all_guides)
                ],
            },
        }
    )
    cards = "".join(
        f'<a class="card" href="/guides/{g["slug"]}/">'
        f'<span class="tag">{html.escape(g.get("category", "Guide"))} · {html.escape(compute_read_time(g))}</span>'
        f'<h3>{html.escape(g["title"])}</h3>'
        f'<p>{html.escape(g["card_summary"])}</p></a>'
        for g in all_guides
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
<style>{SHARED_CSS}</style>
</head>
<body>
{render_nav(product, ct)}
<section class="hero">
  <div class="wrap">
    <div class="eyebrow">Pereska Field Library</div>
    <h1>Cactus Field Guides for <em>Real Growers</em></h1>
    <p class="lead">Botanically grounded care notes, lookalike comparisons, and diagnostic walkthroughs built for windowsill growers and serious collectors alike.</p>
  </div>
</section>
<main class="article-body">
  <div class="wrap">
    <aside class="disclosure" aria-label="Editorial note">
      <strong>Editorial note:</strong> Published by {html.escape(product["publisher_name"])}, makers of Pereska. Every guide is written for real growing conditions with honest uncertainty notes, zero calendar watering traps, and clean Markdown mirrors for reference tools. Also try our free interactive <a href="/#tools">Soil Grit Calculator and Rot vs. Corking Checker</a>.
    </aside>
    <div class="cards">{cards}</div>
    {render_cta_box(product, ct, "Identify lookalikes & diagnose rot with Pereska", "Specialist AI for 2,000+ cacti & succulents, rarity appraisals, Multi-Photo Doctor, and soil-check care on iOS, iPadOS & Android.")}
  </div>
</main>
{render_footer(product, ct)}
</body>
</html>
"""


def write_sitemap(all_guides: List[Dict[str, Any]], product: Dict[str, Any]) -> None:
    base_url = product["site_url"]
    home_lastmod = product["homepage_lastmod"]
    hub_lastmod = max(
        (g.get("date_modified", g["date_published"]) for g in all_guides),
        default=home_lastmod,
    )
    urls = [
        f"  <url><loc>{base_url}/</loc><lastmod>{home_lastmod}</lastmod></url>",
        f"  <url><loc>{base_url}/guides/</loc><lastmod>{hub_lastmod}</lastmod></url>",
    ]
    for g in all_guides:
        mod = g.get("date_modified", g["date_published"])
        urls.append(f"  <url><loc>{base_url}/guides/{g['slug']}/</loc><lastmod>{mod}</lastmod></url>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls)
        + "\n</urlset>\n"
    )
    (SITE_DIR / "sitemap.xml").write_text(xml, encoding="utf-8")


def write_llms_files(all_guides: List[Dict[str, Any]], product: Dict[str, Any]) -> None:
    base_url = product["site_url"]
    as_of = product["verified_as_of"]
    p = product["pricing"]

    guide_html_lines = "\n".join(
        f"- [{g['title']}]({base_url}/guides/{g['slug']}/): {g['card_summary']} (Markdown: {base_url}/guides/{g['slug']}.md)"
        for g in all_guides
    )

    llms_txt = f"""# {product['name']}

> {product['tagline']} {product['botanical_origin']} {product['species_scope']} {product['accuracy_statement']}

Specifications verified as of {as_of}:

- Publisher: {product['publisher_name']} ({product['publisher_url']})
- Platforms: {product['operating_system']}
- iOS App Store: {product['install_url']} (App ID {product['app_id']})
- Google Play: {product['play_store_url']} (Package {product['android_package']})
- Free tier: {p['free_tier_summary']}
- Pereska Pro: {p['pro_summary']}
- Privacy & data ownership: {" ".join(product['privacy_highlights'])}
- Honest limitations: {" ".join(product['limitations'])}

## Official Pages & Free Web Tools
- [Pereska Homepage]({base_url}/): Product showcase, interactive Cactus Soil Grit Calculator, interactive Rot vs. Corking 3-Step Triage Checker, pricing, and FAQ.
- [Guides Index]({base_url}/guides/): Complete botanical field library for cactus growers.
- [Full Reference (llms-full.txt)]({base_url}/llms-full.txt): Complete product reference and full Markdown archive of all {len(all_guides)} botanical guides.
- [Privacy Policy]({product['privacy_url']}): Official privacy policy from {product['publisher_name']}.
- [Terms of Service]({product['terms_url']}): Official terms of service from {product['publisher_name']}.

## Botanical Guides
{guide_html_lines}
"""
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
        full_sections.append(render_guide_markdown(g, product).strip())
        full_sections.append("")
        full_sections.append("---")
        full_sections.append("")

    (SITE_DIR / "llms-full.txt").write_text("\n".join(full_sections).strip() + "\n", encoding="utf-8")


def clean_stale_outputs(valid_slugs: set[str]) -> None:
    if not GUIDES_DIR.exists():
        return
    for entry in GUIDES_DIR.iterdir():
        if entry.is_dir() and entry.name not in valid_slugs:
            shutil.rmtree(entry)
            print(f"Removed stale guide dir: /guides/{entry.name}/")
        elif entry.is_file() and entry.suffix == ".md" and entry.stem not in valid_slugs:
            entry.unlink()
            print(f"Removed stale markdown file: /guides/{entry.name}")


def write_headers(all_guides: List[Dict[str, Any]], product: Dict[str, Any]) -> None:
    base_url = product["site_url"]
    lines = [
        "/assets/*",
        "  Cache-Control: public, max-age=604800",
        "/*",
        "  X-Content-Type-Options: nosniff",
        "  Referrer-Policy: strict-origin-when-cross-origin",
        "/llms.txt",
        "  Content-Type: text/plain; charset=utf-8",
        "/llms-full.txt",
        "  Content-Type: text/plain; charset=utf-8",
    ]
    for g in all_guides:
        slug = g["slug"]
        lines.extend(
            [
                f"/guides/{slug}.md",
                f'  Link: <{base_url}/guides/{slug}/>; rel="canonical"',
                "  Content-Type: text/markdown; charset=utf-8",
            ]
        )
    (SITE_DIR / "_headers").write_text("\n".join(lines) + "\n", encoding="utf-8")


def sync_homepage_guides(all_guides: List[Dict[str, Any]]) -> None:
    index_path = SITE_DIR / "index.html"
    if not index_path.exists():
        return
    html_text = index_path.read_text(encoding="utf-8")
    start_marker = "<!-- GUIDES:START -->"
    end_marker = "<!-- GUIDES:END -->"
    if start_marker not in html_text or end_marker not in html_text:
        return
    cards = "\n".join(
        f'      <a class="guide-card" href="/guides/{g["slug"]}/">'
        f'<span class="gtag">{html.escape(g.get("category", "Guide"))}</span>'
        f'<h3>{html.escape(g["short_title"])}</h3>'
        f'<p>{html.escape(g["card_summary"])}</p></a>'
        for g in all_guides[:6]
    )
    block = f'{start_marker}\n    <div class="guide-grid">\n{cards}\n    </div>\n    {end_marker}'
    pattern = re.compile(re.escape(start_marker) + r".*?" + re.escape(end_marker), re.S)
    updated = pattern.sub(block, html_text, count=1)
    index_path.write_text(updated, encoding="utf-8")


def main() -> int:
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    GUIDES_DIR.mkdir(parents=True, exist_ok=True)

    product = load_product()
    guide_files = sorted(CONTENT_DIR.glob("*.json"))
    all_guides = [json.loads(p.read_text(encoding="utf-8")) for p in guide_files]
    all_guides.sort(key=lambda g: (g.get("order", 99), g.get("date_published", "")))

    validate_guides(all_guides, product)
    clean_stale_outputs({g["slug"] for g in all_guides})

    for g in all_guides:
        out_dir = GUIDES_DIR / g["slug"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out_html = render_guide_html(g, all_guides, product)
        (out_dir / "index.html").write_text(out_html, encoding="utf-8")
        out_md = render_guide_markdown(g, product)
        (GUIDES_DIR / f"{g['slug']}.md").write_text(out_md, encoding="utf-8")
        print(f"Built /guides/{g['slug']}/index.html + .md ({compute_read_time(g)})")

    (GUIDES_DIR / "index.html").write_text(render_guides_hub(all_guides, product), encoding="utf-8")
    print(f"Built /guides/index.html ({len(all_guides)} guides)")

    blog_dir = ROOT / "content" / "blog"
    has_blog = blog_dir.exists() and any(blog_dir.glob("*.json"))
    if has_blog:
        import sys
        sys.path.insert(0, str(ROOT / "tools" / "blog"))
        import build_blog as blog_mod
        post_files = sorted(blog_dir.glob("*.json"))
        all_posts = [json.loads(p.read_text(encoding="utf-8")) for p in post_files]
        all_posts.sort(key=lambda p: (p.get("date_published", ""), p.get("slug", "")), reverse=True)
        blog_mod.write_unified_seo_files(all_guides, all_posts, product)
        sync_homepage_guides(all_guides)
        print("Updated unified sitemap.xml, llms.txt, llms-full.txt, _headers (preserving blog posts), and homepage guides")
    else:
        write_sitemap(all_guides, product)
        write_llms_files(all_guides, product)
        write_headers(all_guides, product)
        sync_homepage_guides(all_guides)
        print("Updated sitemap.xml, llms.txt, llms-full.txt, _headers, homepage guides (robots.txt & _redirects untouched)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
