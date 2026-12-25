"""
Pereska Multi-Agent SEO + GEO Blog Editorial Pipeline (for Antigravity `run_workflow`).

Core Marketing Doctrine (User Principle):
  "Marketing is making someone genuinely realize why something matters,
   and positioning yourself as the exact best solution for it."

Architecture (5 independent stages per article — no agent grades its own work):
  Phase 1: Editorial & Keyword Strategist Agent (real GKP keyword data -> stakes + GEO brief)
  Phase 2: Independent Field-Journal Writer Agent (writes full structured JSON post)
  Phase 3: Parallel 3-Agent Independent Review Board:
             - Reviewer A: SEO & GEO Auditor
             - Reviewer B: Botanical Accuracy & Pereska 2.0 Truth Fact-Checker
             - Reviewer C: De-AI & Stakes-to-Solution Persuasion Critic
  Phase 4: Independent Revision & De-AI Polish Agent (applies all fixes + writes JSON)
  Phase 5: Final Gatekeeper QA Agent + Deterministic `build_blog.py` Validation
             (automatically runs a targeted 2nd revision loop if any score < 9 or validation fails)

Expected `args`:
  {
    "topics": [
      {
        "slug": "cactus-turning-yellow-causes-rescue",
        "category": "Cactus Doctor",
        "keyword_evidence": {
          "source": "Google Keyword Planner (US, English)",
          "captured_date": "2026-12-25",
          "primary_keyword": "...",
          "avg_monthly_searches": "...",
          "competition": "Low",
          "competition_index": 12,
          "cpc_low_usd": "...",
          "cpc_high_usd": "...",
          "secondary_keywords": [...]
        },
        "target_pereska_feature": "Multi-Photo Cactus Doctor / Care Calendar / Toxic Lookalike Alerts / Rarity Appraisal",
        "related_guide_slugs": ["cactus-corking-vs-rot"]
      }
    ],
    "publish_date": "2026-12-25"
  }
"""

import json
import pathlib
import subprocess

REPO = pathlib.Path("/Users/nerothem/Desktop/pereska-web")
BLOG_DIR = REPO / "content" / "blog"
GUIDES_DIR = REPO / "content" / "guides"
PRODUCT_JSON = (REPO / "content" / "product.json").read_text(encoding="utf-8")

topics = args.get("topics", [])
publish_date = args.get("publish_date", "2026-12-25")

existing_guides = sorted(p.stem for p in GUIDES_DIR.glob("*.json"))
existing_posts = sorted(p.stem for p in BLOG_DIR.glob("*.json"))

BLOG_JSON_SCHEMA_DOC = """
Exact JSON schema required for content/blog/<slug>.json:
{
  "slug": "<kebab-case-slug>",
  "meta_title": "<= 60 chars, primary keyword upfront, compelling, zero em-dashes",
  "title": "Clear, high-trust editorial H1 title (zero em-dashes)",
  "short_title": "Short 2-5 word breadcrumb/card label",
  "subtitle": "1 crisp sentence explaining what the grower will diagnose or decide",
  "description": "<= 155 chars meta description with primary keyword and clear benefit",
  "category": "Cactus Doctor | Botanical ID | Rare & Collector | Seasonal Care | Rescue & Rehab",
  "date_published": "YYYY-MM-DD",
  "date_modified": "YYYY-MM-DD",
  "ct": "blog_<short_snake_slug>",
  "og_image_path": "/assets/og.jpg",
  "card_summary": "1-2 crisp sentences for hub/related cards",
  "keywords": ["primary keyword", "secondary 1", "secondary 2", "..."],
  "keyword_evidence": { ... exact verified Google Keyword Planner object passed in ... },
  "disclosure": "Honest 1-2 sentence Pereska Botanical Desk editorial disclosure (never medical/vet advice)",
  "stakes_hook": "2-3 concrete sentences making the reader realize WHY getting this wrong costs them their plant, money, or safety — before diving into steps",
  "tldr": "Direct 2-sentence quotable GEO answer to the exact search query",
  "tldr_bullets": ["3-4 crisp, specific, scannable takeaways with real physical tests or numbers"],
  "sections": [
    {
      "heading": "Specific H2 answering a real grower question",
      "paragraphs": ["Concrete, plain-English grower paragraphs (short, vivid, zero fluff)"],
      "callout": "Optional high-value safety or don't-cut warning",
      "bullets": ["Optional specific checklist items with **bold lead-ins**"],
      "table": { "headers": ["Col 1", "Col 2", "Col 3"], "rows": [["a", "b", "c"]] },
      "subsections": [{ "heading": "H3", "paragraphs": ["..."], "bullets": ["..."] }],
      "cta": { "title": "Contextual Pereska 2.0 feature headline", "subtitle": "Specific explanation of how Pereska solves this exact pain point" }
    }
  ],
  "sources": [
    { "label": "Real authoritative horticultural/extension/botanical source", "url": "https://...", "note": "What this reference verifies" }
  ],
  "faqs": [
    { "q": "Real high-intent People-Also-Ask question?", "a": "Direct 2-3 sentence answer with concrete facts" }
  ],
  "bottom_cta": {
    "title": "Specific action headline tied to the article",
    "subtitle": "Honest Pereska 2.0 value prop (2 free daily scans, Multi-Photo Cactus Doctor, etc.)"
  },
  "related_guide_slugs": ["valid-slug-from-existing-guides"]
}
STRICT RULES:
- ZERO em-dashes (— / U+2014) ANYWHERE in the JSON! Use colons, parentheses, or periods.
- ZERO banned AI phrases ("In today's", "delve", "tapestry", "vibrant", "stunning", "game-changer", "let's dive in", "in conclusion", "whether you're a beginner or", "elevate your", "boasts", "showcases", "seamless", "look no further", "it's worth noting").
- NEVER fabricate percentages, fake laboratory studies, or fake personal anecdotes ("Last Tuesday my grandmother's cactus..."). Write as an experienced, calm horticultural desk sharing verifiable field checks.
- Include at least 1 real diagnostic comparison table, 1 mid-article contextual Pereska CTA (natural bridge from stakes -> solution), 4-5 real FAQs, 3+ real authoritative sources (University Extension, Kew/POWO, LLIFLE, Cactus & Succulent Society, ASPCA/poison control where relevant), and 1-2 natural internal links to /guides/<slug>/ or /#tools.
"""


async def produce_article(topic):
    slug = topic["slug"]
    ke = topic["keyword_evidence"]
    target_path = BLOG_DIR / f"{slug}.json"
    log(f"Starting pipeline for [{slug}] | GKP keyword: '{ke['primary_keyword']}' ({ke['avg_monthly_searches']}/mo, comp={ke['competition']})")

    # ---- STAGE 1: Independent Editorial & Marketing Strategist ----
    phase(f"{slug} · 1. Strategist Brief")
    brief = await agent(
        f"""You are an independent SEO, GEO, and Conversion Marketing Strategist for Pereska (pereska.app).

Core Marketing Doctrine:
"Marketing is making someone genuinely realize why something matters, and positioning yourself as the exact best solution for it."

Product Truth (ONLY reference real features):
{PRODUCT_JSON}

Existing Guide Slugs (DO NOT cannibalize; cross-link where helpful): {existing_guides}
Existing Blog Slugs (DO NOT cannibalize): {existing_posts}

Target Topic & Verified Google Keyword Planner Data:
{json.dumps(topic, ensure_ascii=False, indent=2)}

Produce a razor-sharp Editorial & Conversion Brief:
1. Exact reader mindset & urgent stakes: What costly mistake is this searcher 5 minutes away from making? How do we make them feel the real importance of getting this right without fearmongering?
2. Primary + secondary GKP keyword map (natural placement in title, H1, H2s, FAQs — zero stuffing).
3. GEO Direct-Answer Architecture: Exact 2-sentence direct answer AI search engines (ChatGPT/Perplexity/Google AI Overviews) should quote verbatim, plus the concrete diagnostic table that makes this page the best reference on the web.
4. Natural Pereska 2.0 Solution Bridge: Which EXACT shipped Pereska 2.0 feature ({topic.get('target_pereska_feature')}) solves the hard part the reader cannot reliably do by eye alone, and where in the flow it belongs so it feels helpful rather than salesy.
5. Authoritative external sources to cite (only real, verifiable domains like extension.umn.edu, ucanr.edu, powo.science.kew.org, llifle.com, aspca.org, rhs.org.uk).
6. Concrete section-by-section outline (4-5 focused H2s + 4-5 PAA-style FAQs).""",
        schema={"type": "string"},
        role=f"Strategist ({slug})",
        model="inherit",
    )

    # ---- STAGE 2: Independent Botanical Writer ----
    phase(f"{slug} · 2. Independent Draft")
    draft_json_str = await agent(
        f"""You are an independent horticultural writer for the Pereska Botanical Desk.
Write like a seasoned desert-plant grower speaking to another grower across a greenhouse bench: calm, specific, zero fluff, concrete physical checks (skewer firmness, root collar color, areole wool, pot dry-down days, °F/°C numbers, grit percentages).

Follow this Editorial Brief closely:
{brief}

Required Product Truth (never invent features):
{PRODUCT_JSON}

Topic & Verified Google Keyword Planner Data (copy `keyword_evidence` verbatim into the JSON):
{json.dumps(topic, ensure_ascii=False, indent=2)}
Publish Date: {publish_date}

{BLOG_JSON_SCHEMA_DOC}

CRITICAL ANTI-AI VOICE RULES:
- Start straight in the real problem. NEVER open with "Cacti are beloved low-maintenance houseplants..." or "If you've ever noticed...".
- Vary sentence lengths naturally. Mix crisp 7-word verdicts with grounded explanatory sentences.
- Never pad every section with identical 3-bullet structures. Use prose, a tight diagnostic table, and selective checklists only where a checklist genuinely helps the grower act.
- Make the reader genuinely grasp WHY this mistake is irreversible or expensive BEFORE introducing Pereska 2.0 as the practical tool built for that exact moment.
- Zero em-dashes (—). Ensure meta_title <= 60 chars and description <= 155 chars.

Return ONLY the complete, valid JSON object as a string.""",
        schema={"type": "string"},
        role=f"Writer ({slug})",
        model="inherit",
    )

    # ---- STAGE 3: Parallel 3-Agent Independent Review Board ----
    phase(f"{slug} · 3. Parallel Review Board")
    review_angles = [
        (
            "SEO & GEO Auditor",
            f"""You are an independent SEO & GEO Auditor. Review this draft JSON strictly against the verified Google Keyword Planner data and technical constraints.
Check:
1. `meta_title` length (MUST be <= 60 chars) and `description` length (MUST be <= 155 chars) — count exact characters!
2. Primary & secondary GKP keywords woven naturally into H1, early intro, H2s, table, and FAQs without stuffing.
3. GEO quotability: Is `tldr` a crisp, standalone direct answer that an AI engine would cite? Are the FAQs real user questions with direct answers?
4. Internal linking: Does it naturally link to relevant `/guides/<slug>/` or `/#tools` where useful, without cannibalizing existing guides ({existing_guides})?
5. JSON validity and zero em-dashes (U+2014).
Give a score 1-10 and list specific, actionable fixes.""",
        ),
        (
            "Botanical & Product Truth Reviewer",
            f"""You are an independent Botanist & Pereska Product Fact-Checker.
Audit this draft JSON for:
1. Botanical & horticultural accuracy: Latin binomials italicized properly (*Genus species*), accurate physiology (corking vs rot, pests, light/PPFD, dormancy, soil physics, *Euphorbia* latex vs true Cactaceae areoles), realistic temperature/watering ranges.
2. Safety honesty: No medical or veterinary diagnosis claims; clear gloves/eye protection or vet warnings where toxic.
3. Pereska 2.0 Product Truth (compare against {PRODUCT_JSON}): Every mention of Pereska MUST match shipped features (2 free daily scans, 2,000+ species, Strong/Possible match + Close Matches, 4-tier rarity & Est. Retail, visual Appraisal Cards, Multi-Photo Cactus Doctor comparing up to 3 photos + watering log + 7d re-check reminders, Watered / Still damp +7d / Dry · Skipped Care Calendar, EXIF GPS stripping, free CSV export). Flag any exaggeration or hallucinated feature.
4. External source URLs: Flag any suspicious or likely-broken URLs.
Give a score 1-10 and list exact corrections.""",
        ),
        (
            "De-AI & Marketing Resonance Critic",
            """You are a ruthless Editor-in-Chief specializing in De-AI-ing (去 AI 味) and high-trust conversion writing.
Evaluate on TWO axes:
A) Human Voice / Zero AI Smell (1-10):
   - Hunt down EVERY generic intro, robotic transition ("Furthermore", "Moreover", "Additionally", "Importantly", "It is crucial"), symmetric bullet padding, throat-clearing filler, hype adjective ("iconic", "stunning", "vibrant", "effortless"), and em-dash.
   - Quote the exact weakest/most robotic sentences and show how a real cactus grower would say them sharply.
B) Stakes-to-Solution Persuasion (1-10):
   - Principle: "Marketing is making someone genuinely realize why something matters, and positioning yourself as the exact best solution for it."
   - Does the reader genuinely FEEL the real-world stakes early?
   - Does the bridge to Pereska 2.0 feel earned, specific, and indispensable rather than a bolted-on banner ad?
Give both scores (1-10) and concrete line-level rewrite instructions.""",
        ),
    ]

    reviews = await parallel(
        review_angles,
        lambda item: agent(
            f"""{item[1]}

Keyword Evidence:
{json.dumps(ke, ensure_ascii=False, indent=2)}

Draft JSON to Review:
{draft_json_str}""",
            schema={"type": "string"},
            role=f"{item[0]} ({slug})",
            model="inherit",
        ),
    )

    # ---- STAGE 4: Independent Revision, De-AI Polish & Save ----
    phase(f"{slug} · 4. Revision & De-AI Polish")
    polish_result = await agent(
        f"""You are an independent Senior Editor responsible for producing the publication-ready final JSON for `/Users/nerothem/Desktop/pereska-web/content/blog/{slug}.json`.

You have the original draft AND three independent expert critiques below.
Your job:
1. Resolve EVERY critical and major issue from all 3 reviewers.
2. Ruthlessly strip AI phrasing, cut unnecessary filler, sharpen concrete grower details, and make the Stakes -> Real Craft -> Pereska 2.0 Solution arc seamless and authentic.
3. Verify character counts strictly:
   - `meta_title`: <= 60 chars
   - `description`: <= 155 chars
   - ZERO em-dashes (U+2014 / —) anywhere!
   - Preserve exact `keyword_evidence` object verbatim.
   - Ensure `date_published` and `date_modified` are `{publish_date}`.
4. Write the final valid JSON directly to `{target_path}` using `write_file` (Overwrite=true).
5. Run `python3 /Users/nerothem/Desktop/pereska-web/tools/blog/build_blog.py` via `run_command` to verify it passes EVERY automated schema, length, GKP-evidence, and De-AI lint check! Fix any validation error immediately until `build_blog.py` exits 0.

Original Draft:
{draft_json_str}

--- REVIEW 1 (SEO & GEO) ---
{reviews[0]}

--- REVIEW 2 (BOTANICAL & PRODUCT TRUTH) ---
{reviews[1]}

--- REVIEW 3 (DE-AI & MARKETING RESONANCE) ---
{reviews[2]}""",
        schema={
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "meta_title_len": {"type": "integer"},
                "description_len": {"type": "integer"},
                "key_changes": {"type": "array", "items": {"type": "string"}},
                "build_passed": {"type": "boolean"},
            },
            "required": ["path", "meta_title_len", "description_len", "key_changes", "build_passed"],
        },
        role=f"Editor & De-AI ({slug})",
        model="inherit",
    )

    # ---- STAGE 5: Final Independent Gatekeeper QA (+ Auto 2nd Iteration if Needed) ----
    phase(f"{slug} · 5. Final Gatekeeper QA")
    saved_text = target_path.read_text(encoding="utf-8")
    qa = await agent(
        f"""You are the Final Publishing Gatekeeper for Pereska (pereska.app).
Read the finalized blog post JSON below and score it honestly (1-10) on:
- seo_geo_score (keyword alignment, <=60 meta_title, <=155 description, quotable GEO direct answer, FAQs)
- botanical_truth_score (horticultural accuracy, honest uncertainty, exact Pereska 2.0 product accuracy)
- human_voice_score (reads like a real cactus grower's field journal, zero AI clichés, crisp rhythm)
- stakes_conversion_score (reader genuinely realizes why it matters + Pereska 2.0 is the natural best solution)

Pass ONLY if ALL FOUR scores are >= 9 AND there are zero factual/em-dash/lint defects.
If any score < 9, list exact must-fix edits so an automated 2nd polish pass can fix them.

Finalized Post JSON:
{saved_text}""",
        schema={
            "type": "object",
            "properties": {
                "passed": {"type": "boolean"},
                "seo_geo_score": {"type": "integer"},
                "botanical_truth_score": {"type": "integer"},
                "human_voice_score": {"type": "integer"},
                "stakes_conversion_score": {"type": "integer"},
                "remaining_fixes": {"type": "array", "items": {"type": "string"}},
                "verdict_summary": {"type": "string"},
            },
            "required": [
                "passed",
                "seo_geo_score",
                "botanical_truth_score",
                "human_voice_score",
                "stakes_conversion_score",
                "remaining_fixes",
                "verdict_summary",
            ],
        },
        role=f"Gatekeeper ({slug})",
        model="inherit",
    )

    if not qa["passed"] and qa["remaining_fixes"]:
        log(f"[{slug}] Gatekeeper requested 2nd iteration: {qa['remaining_fixes']}")
        phase(f"{slug} · 5b. 2nd Iteration Polish")
        await agent(
            f"""Apply ONLY these remaining Gatekeeper fixes to `{target_path}` (preserving valid JSON, <=60 meta_title, <=155 description, zero em-dashes, exact keyword_evidence), then run `python3 /Users/nerothem/Desktop/pereska-web/tools/blog/build_blog.py` to confirm exit code 0:

Remaining Fixes:
{json.dumps(qa['remaining_fixes'], ensure_ascii=False, indent=2)}""",
            schema={"type": "string"},
            role=f"2nd Pass Polish ({slug})",
            model="inherit",
        )

    # Final deterministic build verification
    proc = subprocess.run(
        ["python3", str(REPO / "tools" / "blog" / "build_blog.py")],
        capture_output=True,
        text=True,
        cwd=str(REPO),
    )
    if proc.returncode != 0:
        raise RuntimeError(f"build_blog.py failed for {slug}:\n{proc.stderr}\n{proc.stdout}")

    log(
        f"COMPLETED [{slug}] | QA scores: SEO/GEO={qa['seo_geo_score']}, "
        f"Botanical={qa['botanical_truth_score']}, Voice={qa['human_voice_score']}, "
        f"Stakes->Solution={qa['stakes_conversion_score']}"
    )
    return {
        "slug": slug,
        "keyword": ke["primary_keyword"],
        "monthly_searches": ke["avg_monthly_searches"],
        "competition": ke["competition"],
        "qa": qa,
        "polish": polish_result,
    }


results = await pipeline(topics, produce_article)
print(json.dumps(results, ensure_ascii=False, indent=2))
