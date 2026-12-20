# Pereska Web (`pereska.app`)

Static marketing site, interactive botanical tools, and zero-dependency SEO + GEO guide generator for **Cactus Identifier: Pereska** (iOS App Store ID `6762446386`, Google Play `com.novarights.identifier.cactus`).

## Structure

- `content/product.json` — Single source of truth for Pereska metadata, store links, pricing, and botanical notes.
- `content/guides/*.json` — Structured source files for the 8 botanical field guides.
- `tools/seo/build_guides.py` — Zero-dependency Python builder generating HTML guides (with validated `Article`, `BreadcrumbList`, `FAQPage`, and `MobileApplication` JSON-LD), Markdown companions (`.md`), `/guides/index.html` (`CollectionPage`), `sitemap.xml`, `llms.txt`, `llms-full.txt`, `_headers`, and homepage guide cards.
- `site/` — Ready-to-deploy Cloudflare Pages output directory (`index.html`, `guides/`, `assets/`, `_headers`, `_redirects`, `robots.txt`, `sitemap.xml`, `llms.txt`, `llms-full.txt`).

## Rebuilding Guides

```bash
python3 tools/seo/build_guides.py
```
