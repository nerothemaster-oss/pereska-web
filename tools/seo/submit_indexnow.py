#!/usr/bin/env python3
"""
Zero-dependency IndexNow submitter for pereska.app.

Pings https://api.indexnow.org/indexnow (shared across Bing, ChatGPT Search,
Microsoft Copilot, DuckDuckGo, and Yandex) with all live canonical URLs from
site/sitemap.xml (or explicit URLs passed on the CLI).

Usage:
    python3 tools/seo/submit_indexnow.py
    python3 tools/seo/submit_indexnow.py https://pereska.app/blog/my-new-post/
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List

ROOT = Path(__file__).resolve().parents[2]
PRODUCT_PATH = ROOT / "content" / "product.json"
SITEMAP_PATH = ROOT / "site" / "sitemap.xml"
INDEXNOW_ENDPOINT = "https://api.indexnow.org/indexnow"


def load_sitemap_urls() -> List[str]:
    tree = ET.parse(SITEMAP_PATH)
    root = tree.getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [el.text.strip() for el in root.findall("sm:url/sm:loc", ns) if el.text]
    if not urls:
        urls = [el.text.strip() for el in root.findall(".//loc") if el.text]
    return urls


def main(argv: List[str]) -> int:
    product = json.loads(PRODUCT_PATH.read_text(encoding="utf-8"))
    key = product.get("indexnow_key", "").strip()
    if not key:
        print("ERROR: content/product.json is missing 'indexnow_key'", file=sys.stderr)
        return 1

    site_url = product["site_url"].rstrip("/")
    host = urllib.parse.urlparse(site_url).netloc
    key_file = ROOT / "site" / f"{key}.txt"
    if not key_file.exists():
        key_file.write_text(key, encoding="utf-8")
        print(f"Created missing key verification file: site/{key}.txt")

    url_list = argv if argv else load_sitemap_urls()
    if not url_list:
        print("No URLs found to submit.", file=sys.stderr)
        return 1

    payload = {
        "host": host,
        "key": key,
        "keyLocation": f"{site_url}/{key}.txt",
        "urlList": url_list,
    }
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        INDEXNOW_ENDPOINT,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "Pereska-IndexNow/1.0",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.status
            resp_body = resp.read().decode("utf-8", errors="replace").strip()
            print(f"IndexNow HTTP {status}: submitted {len(url_list)} URLs for {host}")
            if resp_body:
                print(resp_body)
            return 0 if status in (200, 202) else 1
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace").strip()
        print(f"IndexNow HTTP {exc.code}: {err_body}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"IndexNow request failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
