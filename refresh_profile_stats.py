"""Refresh the RitwikCodes profile cards from GitHub's public data."""
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree
from xml.sax.saxutils import escape
import json
import os
import re

USER = "RitwikCodes"
API = "https://api.github.com"
ROOT = Path(__file__).resolve().parents[2]


def fetch(url, *, api=False):
    headers = {"User-Agent": "RitwikCodes-profile-stats"}
    if api:
        if urlsplit(url).netloc != "api.github.com":
            raise ValueError("Unexpected host for an API request")
        headers["Accept"] = "application/vnd.github+json"
    token = os.environ.get("GITHUB_TOKEN") if api else None
    if token:
        headers["Authorization"] = f"Bearer {token}"

    def read():
        with urlopen(Request(url, headers=headers), timeout=15) as response:
            return response.read().decode("utf-8")

    try:
        return read()
    except HTTPError as error:
        if not token or error.code not in (401, 403):
            raise
        # Public endpoints also work without repository-scoped credentials.
        del headers["Authorization"]
        return read()


def api_json(path, **query):
    suffix = "?" + urlencode(query) if query else ""
    return json.loads(fetch(f"{API}{path}{suffix}", api=True))


class Calendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells = {}
        self.counts = {}
        self.tip = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "td" and "data-date" in attrs and "data-level" in attrs:
            self.cells[attrs["id"]] = (
                date.fromisoformat(attrs["data-date"]), int(attrs["data-level"])
            )
        elif tag == "tool-tip" and attrs.get("for", "").startswith("contribution-day-"):
            self.tip = attrs["for"]

    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None

    def handle_data(self, text):
        match = re.search(r"\b(No|[\d,]+) contributions? on\b", text)
        if self.tip and match:
            value = match[1]
            self.counts[self.tip] = 0 if value == "No" else int(value.replace(",", ""))


def get_calendar(today):
    html = fetch(f"https://github.com/users/{USER}/contributions")
    parser = Calendar()
    parser.feed(html)
    if not parser.cells or parser.cells.keys() != parser.counts.keys():
        raise ValueError("Cannot reconcile the GitHub contribution calendar and its tooltips")
    days = sorted((day, level, parser.counts[key]) for key, (day, level) in parser.cells.items())
    if any(a[0] + timedelta(days=1) != b[0] for a, b in zip(days, days[1:])):
        raise ValueError("Contribution calendar is missing days or has duplicates")
    if any(not 0 <= level <= 4 for _, level, _ in days):
        raise ValueError("Invalid GitHub contribution level")
    if abs((days[-1][0] - today).days) > 1:
        raise ValueError("Contribution calendar does not cover the current date")

    heading = re.search(
        r'id="js-contribution-activity-description"[^>]*>\s*([\d,]+)\s+contributions?', html
    )
    total = sum(count for _, _, count in days)
    if not heading or total != int(heading[1].replace(",", "")):
        raise ValueError("Daily figures do not match GitHub's contribution total")
    return days


def get_repositories():
    repositories = []
    page = 1
    while True:
        batch = api_json(f"/users/{USER}/repos", type="owner", per_page=100, page=page)
        if not isinstance(batch, list):
            raise ValueError("Unexpected public repository response")
        repositories.extend(repo for repo in batch if not repo["private"] and not repo["fork"])
        if len(batch) < 100:
            return repositories
        page += 1


def search_total(kind):
    result = api_json("/search/issues", q=f"author:{USER} is:{kind} is:public", per_page=1)
    if result["incomplete_results"]:
        raise ValueError(f"GitHub returned incomplete {kind} search results")
    return result["total_count"]


def get_languages(repositories):
    totals = Counter()
    for repo in repositories:
        totals.update(api_json(f"/repos/{repo['full_name']}/languages"))
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))
    if len(ranked) > 5:
        return ranked[:4] + [("Other", sum(size for _, size in ranked[4:]))]
    return ranked


def streaks(days, today):
    longest = running = 0
    for _, _, count in days:
        running = running + 1 if count else 0
        longest = max(longest, running)

    # An empty current day does not break a streak until the day is over.
    eligible = [item for item in days if item[0] <= today]
    if eligible and eligible[-1][0] == today and eligible[-1][2] == 0:
        eligible.pop()
    current = 0
    for _, _, count in reversed(eligible):
        if count == 0:
            break
        current += 1
    return current, longest


def date_label(day):
    return f"{day.day} {day:%b %Y}"


def text(x, y, value, size=24, color="#fdfdfd", weight=500, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'fill="{color}" text-anchor="{anchor}">{escape(str(value))}</text>'
    )


def rect(x, y, width, height, fill, radius=0):
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}"/>'


def graphic(width, height, title, body):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">
<title id="title">{escape(title)}</title>
<style>
@media (prefers-reduced-motion: no-preference) {{
  .snapshot {{ animation: enter .65s ease-out both; }}
}}
@keyframes enter {{ from {{ opacity:.55;transform:translateY(5px); }} to {{ opacity:1;transform:translateY(0); }} }}
</style>
{rect(0, 0, width, height, '#111633', 18)}
<g class="snapshot" font-family="Segoe UI, Arial, sans-serif">
{chr(10).join(body)}
</g>
</svg>
'''


def days_label(value):
    return f"{value} day" + ("s" if value != 1 else "")


def render_stats(days, repositories, prs, issues, languages, today):
    total = sum(count for _, _, count in days)
    current, longest = streaks(days, today)
    stars = sum(repo["stargazers_count"] for repo in repositories)
    checked = date_label(today)
    stats = [
        text(36, 53, "GitHub stats", 33, weight=750),
        text(1084, 51, f"Checked {checked}", 23, "#d7ddff", anchor="end"),
    ]
    for i, (label, value, tone) in enumerate([
        ("Contributions", total, "#d0ff48"),
        ("Current streak", days_label(current), "#ffcf93"),
        ("Longest streak", days_label(longest), "#c7eade"),
    ]):
        x = 36 + i * 353
        stats.extend([
            rect(x, 76, 342, 127, "#172353", 13),
            text(x + 21, 137, value, 42, tone, 760),
            text(x + 21, 175, label, 23),
        ])
    for i, (label, value) in enumerate([
        ("Public repos", len(repositories)), ("Stars earned", stars),
        ("Public PRs", prs), ("Public issues", issues),
    ]):
        x = 36 + i * 265
        stats.extend([text(x, 260, value, 34, "#d0ff48", 740), text(x, 292, label, 21, "#d7ddff")])
    stats.extend([rect(36, 317, 1048, 1, "#6371af"), text(36, 363, "Languages by code size", 27, weight=720)])
    total_bytes = sum(size for _, size in languages)
    if total_bytes:
        x = 36
        colors = ["#d0ff48", "#a3b4ff", "#ffcf93", "#c7eade", "#ffd6df"]
        for i, (language, size) in enumerate(languages):
            share = size / total_bytes
            width = 1048 * share
            stats.append(rect(round(x, 3), 386, round(width, 3), 19, colors[i]))
            x += width
            legend_x = 36 + i * (1048 // len(languages))
            stats.extend([
                rect(legend_x, 430, 12, 12, colors[i], 3),
                text(legend_x + 20, 442, f"{language} {share:.1%}", 19),
            ])
    else:
        stats.append(text(36, 420, "No language data reported", 23, "#d7ddff"))

    title = (
        f"RitwikCodes GitHub stats checked {checked}: {total} contributions, "
        f"{days_label(current)} current streak, {days_label(longest)} longest streak, "
        f"{len(repositories)} public non-fork repos, {stars} stars, {prs} public PRs, {issues} public issues."
    )
    return graphic(1120, 476, title, stats)


def render_activity(days):
    end = days[-1][0]
    first_week = end - timedelta(days=(end.weekday() + 1) % 7 + 17 * 7)
    recent = [item for item in days if item[0] >= first_week]
    period = f"{date_label(recent[0][0])} – {date_label(end)}"
    chart = [
        text(36, 49, "Contribution activity", 31, weight=750),
        text(1084, 48, period, 22, "#d7ddff", anchor="end"),
    ]
    levels = ["#233261", "#3d539c", "#6688cf", "#a3b4ff", "#d0ff48"]
    for day, level, count in recent:
        week, weekday = divmod((day - first_week).days, 7)
        x, y = 95 + week * 54, 94 + weekday * 23
        chart.append(
            f'<rect x="{x}" y="{y}" width="48" height="17" rx="3" fill="{levels[level]}">'
            f"<title>{date_label(day)}: {count} contribution(s)</title></rect>"
        )
    for day_index, label in [(1, "Mon"), (3, "Wed"), (5, "Fri")]:
        chart.append(text(37, 107 + day_index * 23, label, 16, "#d7ddff"))
    chart.extend([text(802, 287, "Less", 17, "#d7ddff"), text(1053, 287, "More", 17, "#d7ddff")])
    for i, color in enumerate(levels):
        chart.append(rect(850 + i * 38, 272, 28, 14, color, 3))
    return graphic(1120, 314, f"GitHub contribution activity, {period}", chart)


def main():
    today = datetime.now(timezone.utc).date()
    days = get_calendar(today)
    repos = get_repositories()
    prs, issues = search_total("pr"), search_total("issue")
    languages = get_languages(repos)
    graphics = {
        "github-stats.svg": render_stats(days, repos, prs, issues, languages, today),
        "contributions.svg": render_activity(days),
    }
    # Validate both outputs before touching either snapshot.
    for svg in graphics.values():
        ElementTree.fromstring(svg)
    for name, svg in graphics.items():
        target = ROOT / name
        if not target.exists() or target.read_text(encoding="utf-8-sig") != svg:
            draft = target.with_suffix(".svg.tmp")
            draft.write_text(svg, encoding="utf-8", newline="\n")
            draft.replace(target)


if __name__ == "__main__":
    main()
