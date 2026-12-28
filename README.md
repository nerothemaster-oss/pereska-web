# Pereska Web (`pereska.app`)

Static marketing site, interactive botanical tools, and zero-dependency SEO + GEO + RSS builder for **Cactus Identifier: Pereska** (iOS App Store ID `6762446386`, Google Play `com.novarights.identifier.cactus`).

## Structure

- `content/product.json`: Single source of truth for Pereska metadata, store links, pricing, IndexNow key, and botanical notes.
- `content/guides/*.json`: Structured source files for the 8 core botanical field guides.
- `content/blog/*.json`: Google Keyword Planner-backed blog posts produced by the 5-stage multi-agent editorial pipeline.
- `content/keyword_research/`: Raw GKP CSV exports (`raw/`), merged keyword index, and prioritized `editorial_backlog.json`.
- `tools/seo/build_guides.py`: Zero-dependency builder generating `/guides/` HTML + `.md` companions, unified `sitemap.xml`, `llms.txt`, `llms-full.txt`, `_headers`, and homepage guide cards.
- `tools/blog/build_blog.py`: Zero-dependency builder generating `/blog/` HTML + `.md` companions, RSS feed (`/blog/feed.xml`), homepage latest-blog cards, and unified SEO/GEO outputs.
- `tools/seo/submit_indexnow.py`: Zero-dependency IndexNow submitter for instant Bing, ChatGPT Search, Copilot, and DuckDuckGo indexing.
- `site/`: Ready-to-deploy Cloudflare Pages output (`index.html`, `404.html`, `guides/`, `blog/`, `assets/`, `_headers`, `_redirects`, `robots.txt`, `sitemap.xml`, `llms.txt`, `llms-full.txt`, and `<indexnow_key>.txt`).

## Rebuilding & Submitting

```bash
python3 tools/seo/build_guides.py
python3 tools/blog/build_blog.py
# After pushing & Cloudflare Pages deployment:
python3 tools/seo/submit_indexnow.py
```
