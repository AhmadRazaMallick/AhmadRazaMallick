"""Refresh public portfolio sections without changing the rest of the README."""
from collections import Counter
from pathlib import Path
import html
import json
import os
import re
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

OWNER = "AhmadRazaMallick"
README = Path(__file__).resolve().parents[1] / "README.md"

def fetch_repositories():
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "portfolio-readme-updater"}
    if os.getenv("GH_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
    repos = []
    page = 1
    while True:
        params = urlencode({"type": "owner", "sort": "created", "direction": "desc", "per_page": 100, "page": page})
        request = Request(f"https://api.github.com/users/{quote(OWNER)}/repos?{params}", headers=headers)
        with urlopen(request, timeout=30) as response:
            batch = json.load(response)
        if not isinstance(batch, list):
            raise ValueError("Unexpected API response")
        repos.extend(batch)
        if len(batch) < 100:
            return repos
        page += 1

def cell(value):
    value = html.escape(" ".join(str(value or "").split()), quote=True)
    for char in ("\\", "|", "[", "]", "*", "_", "`", "~"):
        value = value.replace(char, "\\" + char)
    return value

def build_sections(repos):
    repos = sorted((r for r in repos if not r.get("private", True)
                    and not r.get("fork", False) and not r.get("archived", False)
                    and r.get("owner", {}).get("login", "").casefold() == OWNER.casefold()
                    and r.get("name", "").casefold() != OWNER.casefold()),
                   key=lambda r: r.get("created_at", ""), reverse=True)
    lines = ["| Repository | Focus |", "| :--- | :--- |"]
    for r in repos:
        name = r["name"]
        url = f"https://github.com/{quote(OWNER, safe='')}/{quote(name, safe='')}"
        lines.append(f"| [{cell(name)}]({url}) | {cell(r.get('description') or 'View repository for details')} |")
    if not repos:
        lines.append("| No eligible public projects | New repositories appear after publication. |")
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    forks = sum(int(r.get("forks_count", 0)) for r in repos)
    languages = Counter(r["language"] for r in repos if r.get("language"))
    stats = ["| Public projects | Stars | Forks |", "| :---: | :---: | :---: |",
             f"| {len(repos)} | {stars} | {forks} |", "",
             "**Primary repository languages** (number of projects, not percentage of code):"]
    if languages:
        stats.extend(["", "| Language | Projects |", "| :--- | ---: |"])
        stats.extend(f"| {cell(lang)} | {count} |" for lang, count in sorted(languages.items(), key=lambda x: (-x[1], x[0])))
    else:
        stats.extend(["", "No primary languages reported yet."])
    return "\n".join(lines), "\n".join(stats)

def replace_section(text, name, body):
    start, end = f"<!-- {name}:START -->", f"<!-- {name}:END -->"
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f"Expected exactly one {name} marker pair")
    result, count = re.subn(re.escape(start) + r".*?" + re.escape(end),
                            lambda _: f"{start}\n{body}\n{end}", text, flags=re.S)
    if count != 1:
        raise ValueError(f"Invalid marker order for {name}")
    return result

def main():
    original = README.read_text(encoding="utf-8")
    projects, stats = build_sections(fetch_repositories())
    updated = replace_section(replace_section(original, "PROJECTS", projects), "STATS", stats)
    if updated != original:
        README.write_text(updated, encoding="utf-8")
        print("Updated portfolio")
    else:
        print("No changes")

if __name__ == "__main__":
    main()
