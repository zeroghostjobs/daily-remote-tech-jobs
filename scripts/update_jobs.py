#!/usr/bin/env python3
"""
Daily Remote Tech Jobs Updater — powered by ZeroGhostJobs (https://zeroghostjobs.com)
Fetches fresh remote tech, AI, product, and design jobs directly from public
Ashby and Greenhouse ATS boards (zero agencies, zero aggregators) and updates README.md.
Zero external dependencies (Python 3.9+ stdlib only).
"""

import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README_PATH = ROOT / "README.md"

MAX_AGE_DAYS = 14
MAX_JOBS_SHOWN = 100

# Curated remote-friendly tech & AI companies on public ATS boards
COMPANIES = [
    ("OpenAI", "ashby", "openai"),
    ("Anthropic", "greenhouse", "anthropic"),
    ("Perplexity", "ashby", "perplexity"),
    ("Cohere", "ashby", "cohere"),
    ("Cursor (Anysphere)", "ashby", "anysphere"),
    ("ElevenLabs", "ashby", "elevenlabs"),
    ("LangChain", "ashby", "langchain"),
    ("Modal", "ashby", "modal"),
    ("Deepgram", "ashby", "deepgram"),
    ("AssemblyAI", "ashby", "assemblyai"),
    ("Pinecone", "ashby", "pinecone"),
    ("Replicate", "ashby", "replicate"),
    ("Vercel", "greenhouse", "vercel"),
    ("Supabase", "ashby", "supabase"),
    ("Linear", "ashby", "linear"),
    ("PostHog", "ashby", "posthog"),
    ("Raycast", "ashby", "raycast"),
    ("Resend", "ashby", "resend"),
    ("Grafana Labs", "greenhouse", "grafanalabs"),
    ("Tailscale", "greenhouse", "tailscale"),
    ("Railway", "ashby", "railway"),
    ("Render", "ashby", "render"),
    ("Neon", "greenhouse", "neondatabase"),
    ("ClickHouse", "greenhouse", "clickhouse"),
    ("Temporal", "ashby", "temporal"),
    ("Sentry", "ashby", "sentry"),
    ("Retool", "greenhouse", "retool"),
    ("dbt Labs", "greenhouse", "dbtlabs"),
    ("Airbyte", "ashby", "airbyte"),
    ("PlanetScale", "ashby", "planetscale"),
    ("Clerk", "ashby", "clerk"),
    ("WorkOS", "ashby", "workos"),
    ("Mintlify", "ashby", "mintlify"),
    ("GitLab", "greenhouse", "gitlab"),
    ("Buildkite", "ashby", "buildkite"),
    ("Chainguard", "ashby", "chainguard"),
    ("Vanta", "ashby", "vanta"),
    ("Stripe", "greenhouse", "stripe"),
    ("Ramp", "ashby", "ramp"),
    ("Mercury", "greenhouse", "mercury"),
    ("Deel", "ashby", "deel"),
    ("Remote", "greenhouse", "remotecom"),
    ("Figma", "greenhouse", "figma"),
    ("Notion", "ashby", "notion"),
    ("Webflow", "greenhouse", "webflow"),
    ("Framer", "ashby", "framer"),
    ("Zapier", "greenhouse", "zapier"),
    ("n8n", "ashby", "n8n"),
    ("Cal.com", "ashby", "cal"),
    ("Dub.co", "ashby", "dub"),
    ("Attio", "ashby", "attio"),
    ("Substack", "ashby", "substack"),
    ("Discord", "greenhouse", "discord"),
    ("Reddit", "greenhouse", "reddit"),
    ("Cline", "greenhouse", "cline"),
    ("Lovable", "ashby", "lovable"),
]

TECH_RE = re.compile(
    r"(engineer|developer|software|frontend|backend|full.?stack|devops|sre|platform|"
    r"machine learning|ml\b|ai\b|llm|data scientist|data engineer|product manager|"
    r"product designer|ux|ui|security|infrastructure|cloud|mobile|ios|android)",
    re.IGNORECASE,
)


def parse_iso(val: str):
    if not val:
        return None
    try:
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def fetch_company(entry):
    name, prov, slug = entry
    now = datetime.now(timezone.utc)
    jobs_out = []
    headers = {"User-Agent": "ZeroGhostJobs-DailyFeed/1.0"}
    try:
        if prov == "ashby":
            url = f"https://api.ashbyhq.com/posting-api/job-board/{slug}"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", errors="ignore"))
            for j in data.get("jobs", []):
                title = (j.get("title") or "").strip()
                if not TECH_RE.search(title):
                    continue
                is_remote = bool(j.get("isRemote")) or "remote" in (j.get("location") or "").lower()
                if not is_remote:
                    continue
                dt = parse_iso(j.get("publishedAt"))
                if not dt:
                    continue
                age = (now - dt).days
                if age < 0 or age > MAX_AGE_DAYS:
                    continue
                jobs_out.append({
                    "company": name,
                    "title": title,
                    "location": (j.get("location") or "Remote").strip(),
                    "ats": "Ashby",
                    "url": j.get("jobUrl") or f"https://jobs.ashbyhq.com/{slug}",
                    "published": dt,
                    "age_days": age,
                })

        elif prov == "greenhouse":
            url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=10) as r:
                data = json.loads(r.read().decode("utf-8", errors="ignore"))
            for j in data.get("jobs", []):
                title = (j.get("title") or "").strip()
                if not TECH_RE.search(title):
                    continue
                loc = ((j.get("location") or {}).get("name") or "").strip()
                if "remote" not in loc.lower():
                    continue
                dt = parse_iso(j.get("updated_at"))
                if not dt:
                    continue
                age = (now - dt).days
                if age < 0 or age > MAX_AGE_DAYS:
                    continue
                jobs_out.append({
                    "company": name,
                    "title": title,
                    "location": loc or "Remote",
                    "ats": "Greenhouse",
                    "url": j.get("absolute_url") or f"https://boards.greenhouse.io/{slug}",
                    "published": dt,
                    "age_days": age,
                })
    except Exception:
        pass
    return jobs_out


def clean_md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def main():
    all_jobs = []
    with ThreadPoolExecutor(max_workers=20) as ex:
        futs = [ex.submit(fetch_company, c) for c in COMPANIES]
        for fut in as_completed(futs):
            all_jobs.extend(fut.result())

    # Sort newest first, cap per company so the feed stays diverse
    all_jobs.sort(key=lambda x: x["published"], reverse=True)
    diverse = []
    per_company = {}
    for job in all_jobs:
        cnt = per_company.get(job["company"], 0)
        if cnt >= 4:
            continue
        per_company[job["company"]] = cnt + 1
        diverse.append(job)
        if len(diverse) >= MAX_JOBS_SHOWN:
            break

    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    today_badge = datetime.now(timezone.utc).strftime("%Y--%m--%d")

    lines = [
        "# 🌍 Daily Remote Tech & AI Jobs (Direct ATS Only)",
        "",
        "> **Updated automatically every day via GitHub Actions.** Only fresh remote engineering, AI/ML, product, and design roles (≤14 days old) pulled straight from official company ATS boards (Ashby & Greenhouse). Zero recruiting agencies. Zero ghost jobs.",
        "",
        f"[![Updated Daily](https://img.shields.io/badge/Updated-{today_badge}-2ea44f?style=flat-square)]() "
        f"[![Fresh Roles](https://img.shields.io/badge/Fresh%20Roles-{len(diverse)}-blue?style=flat-square)]() "
        f"[![Max Age](https://img.shields.io/badge/Max%20Age-{MAX_AGE_DAYS}%20Days-brightgreen?style=flat-square)]()",
        "",
        "---",
        "",
        "### Want all **120,000+ direct ATS boards** with salary, timezone & stack filters?",
        "👉 **[ZeroGhostJobs.com](https://zeroghostjobs.com)** — AI job search engine with automated ghost-job filtering.",
        "",
        "**More open-source tools by ZeroGhostJobs:**",
        "- 🏢 [awesome-direct-ats-companies](https://github.com/zeroghostjobs/awesome-direct-ats-companies) — Live-verified directory of tech & AI companies hiring directly on ATS.",
        "- 🕵️ [ghost-job-detector](https://github.com/zeroghostjobs/ghost-job-detector) — Open-source Python CLI to detect ghost jobs before you apply.",
        "",
        "---",
        "",
        f"*Last refreshed: **{now_str}** ({len(all_jobs)} fresh remote roles found across {len(COMPANIES)} tracked companies; showing top {len(diverse)} below, max 4 per company).*",
        "",
        "| Company | Role | Location | Age | Apply Direct |",
        "| :--- | :--- | :--- | :---: | :---: |",
    ]

    for j in diverse:
        age_label = "Today" if j["age_days"] == 0 else f"{j['age_days']}d"
        lines.append(
            f"| **{clean_md(j['company'])}** | {clean_md(j['title'])} | {clean_md(j['location'])} | {age_label} | [Apply ({j['ats']})]({j['url']}) |"
        )

    lines.extend([
        "",
        "---",
        "",
        "⭐ **Star this repo** to bookmark fresh direct-ATS remote jobs every day. Powered by **[ZeroGhostJobs.com](https://zeroghostjobs.com)**.",
        "",
    ])

    README_PATH.write_text("\n".join(lines), encoding="utf-8")

    # Also export machine-readable jobs.json for developers & bots
    json_payload = {
        "updated_at": now_str,
        "source": "https://zeroghostjobs.com",
        "max_age_days": MAX_AGE_DAYS,
        "total_matched": len(all_jobs),
        "jobs": [
            {
                "company": j["company"],
                "title": j["title"],
                "location": j["location"],
                "ats": j["ats"],
                "age_days": j["age_days"],
                "apply_url": j["url"],
            }
            for j in diverse
        ],
    }
    (ROOT / "jobs.json").write_text(json.dumps(json_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Updated README.md and jobs.json with {len(diverse)} fresh remote jobs (from {len(all_jobs)} total matched).")


if __name__ == "__main__":
    main()
