"""Auto-update live repositories and public activity in furuilon's profile README.

Uses only the Python standard library so GitHub Actions needs zero pip installs.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER") or os.environ.get("GITHUB_REPOSITORY_OWNER") or "furuilon"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
README_PATH = Path(os.environ.get("README_PATH", "README.md"))
MAX_REPOS = 6
MAX_EVENTS = 6


def fetch_json(url: str) -> object:
    headers = {
        "User-Agent": "furuilon-profile-updater",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def clean_cell(text: str | None, limit: int = 68) -> str:
    if not text:
        return "—"
    single = re.sub(r"\s+", " ", text).strip()
    if len(single) > limit:
        single = single[: limit - 1].rstrip() + "…"
    return single.replace("|", "\\|")


def build_repos_table(repos: list[dict]) -> str:
    filtered = [
        r
        for r in repos
        if not r.get("fork")
        and not r.get("archived")
        and not r.get("private")
        and r.get("name", "").lower() != USERNAME.lower()
    ]
    filtered.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
    top = filtered[:MAX_REPOS]
    if not top:
        return "_暂无公开原创仓库数据，稍后自动同步。_"

    lines = [
        "| Repository | Stack | Stars | Updated | Description |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for r in top:
        name = r["name"]
        url = r["html_url"]
        lang = r.get("language") or "Misc"
        stars = r.get("stargazers_count", 0)
        pushed = (r.get("pushed_at") or "")[:10] or "—"
        desc = clean_cell(r.get("description"))
        lines.append(f"| [**`{name}`**]({url}) | `{lang}` | ⭐ {stars} | `{pushed}` | {desc} |")
    return "\n".join(lines)


def format_event(ev: dict) -> str | None:
    etype = ev.get("type", "")
    repo = (ev.get("repo") or {}).get("name", "")
    repo_url = f"https://github.com/{repo}" if repo else "https://github.com"
    date = (ev.get("created_at") or "")[:10] or "—"
    payload = ev.get("payload") or {}

    if etype == "PushEvent":
        ref = (payload.get("ref") or "").replace("refs/heads/", "") or "main"
        commits = payload.get("size") or len(payload.get("commits") or []) or 1
        noun = "commit" if commits == 1 else "commits"
        return f"- `{date}` &nbsp;🚀 Pushed `{commits} {noun}` to [`{repo}`]({repo_url}) (`{ref}`)"
    if etype == "PullRequestEvent":
        action = payload.get("action", "updated")
        pr = payload.get("pull_request") or {}
        if action == "closed" and pr.get("merged"):
            action = "merged"
        num = pr.get("number") or payload.get("number")
        ref_txt = f" `#{num}`" if num else ""
        return f"- `{date}` &nbsp;🔀 **{action.capitalize()}** PR{ref_txt} in [`{repo}`]({repo_url})"
    if etype == "IssuesEvent":
        action = payload.get("action", "updated")
        num = (payload.get("issue") or {}).get("number")
        ref_txt = f" `#{num}`" if num else ""
        return f"- `{date}` &nbsp;🎯 **{action.capitalize()}** issue{ref_txt} in [`{repo}`]({repo_url})"
    if etype == "CreateEvent":
        ref_type = payload.get("ref_type", "resource")
        if ref_type == "repository":
            return f"- `{date}` &nbsp;✨ Created repository [`{repo}`]({repo_url})"
        ref = payload.get("ref") or ""
        return f"- `{date}` &nbsp;🌿 Created {ref_type} `{ref}` in [`{repo}`]({repo_url})"
    if etype == "WatchEvent":
        return f"- `{date}` &nbsp;⭐ Starred [`{repo}`]({repo_url})"
    if etype == "ForkEvent":
        return f"- `{date}` &nbsp;🍴 Forked [`{repo}`]({repo_url})"
    if etype == "ReleaseEvent":
        tag = (payload.get("release") or {}).get("tag_name", "")
        tag_txt = f" `{tag}`" if tag else ""
        return f"- `{date}` &nbsp;📦 Published release{tag_txt} in [`{repo}`]({repo_url})"
    return None


def build_activity_feed(events: list[dict]) -> str:
    items: list[str] = []
    for ev in events:
        line = format_event(ev)
        if line:
            items.append(line)
        if len(items) >= MAX_EVENTS:
            break
    if not items:
        return "_暂无近期公开动态，稍后自动同步。_"
    return "\n".join(items)


def replace_block(content: str, marker: str, body: str) -> str:
    pattern = re.compile(
        rf"(<!--\s*{marker}:START\s*-->)(.*?)(<!--\s*{marker}:END\s*-->)",
        re.DOTALL,
    )
    if not pattern.search(content):
        return content
    return pattern.sub(lambda m: f"{m.group(1)}\n{body}\n{m.group(3)}", content, count=1)


def main() -> None:
    content = README_PATH.read_text(encoding="utf-8")
    updated = content

    try:
        repos = fetch_json(
            f"https://api.github.com/users/{USERNAME}/repos?type=owner&sort=pushed&per_page=30"
        )
        if isinstance(repos, list):
            updated = replace_block(updated, "LIVE-REPOS", build_repos_table(repos))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"WARN: repos fetch skipped ({exc})")

    try:
        events = fetch_json(f"https://api.github.com/users/{USERNAME}/events/public?per_page=30")
        if isinstance(events, list):
            updated = replace_block(updated, "LIVE-ACTIVITY", build_activity_feed(events))
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        print(f"WARN: events fetch skipped ({exc})")

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sync_line = f"<sub>⚡ Telemetry auto-synced by GitHub Actions · Last update: `{now_utc}`</sub>"
    updated = replace_block(updated, "LIVE-SYNC", sync_line)

    if updated != content:
        README_PATH.write_text(updated, encoding="utf-8")
        print(f"Updated {README_PATH}")
    else:
        print("No changes detected.")


if __name__ == "__main__":
    main()
