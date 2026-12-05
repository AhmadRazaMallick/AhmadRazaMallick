"""Server-rendered pages for readers and the local editorial desk."""
import re
from datetime import date, datetime
from html import escape
from urllib.parse import urlencode

from newsroom import CATEGORIES


def esc(text):
    return escape(str(text), quote=True)


def date_label(value, weekday=False):
    d = date.fromisoformat(value[:10])
    prefix = d.strftime("%A, ") if weekday else ""
    return f"{prefix}{d.day} {d.strftime('%B %Y')}"


def stamp(row):
    time = datetime.strptime(row["published_at"], "%Y-%m-%dT%H:%M:%SZ")
    return f'{date_label(row["published_at"])} · {time:%H:%M} UTC'


def query_url(**fields):
    return "/?" + esc(urlencode({key: value for key, value in fields.items() if value}))


def link(row):
    return "/story/" + esc(row["slug"])


def layout(title, content, active="", query=""):
    sections = [("front", "Front page", "/")]
    sections.extend((key, value, query_url(category=key)) for key, value in CATEGORIES.items())
    sections.extend([("breaking", "Breaking", "/?edition=breaking"), ("archive", "Archive", "/?edition=archive")])
    links = []
    for key, name, href in sections:
        current = ' aria-current="page"' if key == active else ""
        links.append(f'<a href="{href}"{current}>{name}</a>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#f8f5ed"><title>{esc(title)} | The Northbridge Post</title>
<link rel="stylesheet" href="/static/press.css"></head><body>
<a class="skip" href="#main">Skip to content</a>
<header class="mast wrap"><div class="mastline"><span>Independent campus newspaper</span>
<a href="/desk">Newsroom</a></div><a class="masthead" href="/">The Northbridge Post</a>
<div class="navline"><nav aria-label="Sections">{''.join(links)}</nav>
<form class="search" action="/" method="get" role="search"><input type="search" name="q" maxlength="120"
aria-label="Search stories" placeholder="Search the paper" value="{esc(query)}"><button type="submit">Search</button></form></div></header>
<main id="main" class="wrap">{content}</main>
<footer class="wrap"><span>The Northbridge Post</span><span>Academic News Portal, 2023 · Fictional sample newspaper</span></footer>
</body></html>"""


def card(row):
    return f"""<article class="card"><span class="section-name">{esc(CATEGORIES[row['category']])}</span>
<h3><a href="{link(row)}">{esc(row['title'])}</a></h3><p>{esc(row['summary'])}</p>
<small>{esc(row['byline'])} · {date_label(row['published_at'])}</small></article>"""


def cards(rows):
    return '<div class="grid">' + "".join(card(row) for row in rows) + "</div>"


def front(rows):
    if not rows:
        return layout("Front page", '<h1>Front page</h1><p>No stories have been published yet.</p>', "front")
    lead = rows[0]
    breaking = [r for r in rows if r["breaking"] and r["id"] != lead["id"]][:2]
    label = "Breaking desk" if breaking else "Latest updates"
    sidebar = breaking or rows[1:3]
    sideitems = "".join(f'<article><small>{date_label(r["published_at"])}</small>'
                        f'<h3><a href="{link(r)}">{esc(r["title"])}</a></h3></article>' for r in sidebar)
    more = '<a class="more" href="/?edition=breaking">All breaking stories →</a>' if breaking else ""
    aside = (f'<aside class="bulletin"><h2>{label}</h2>{sideitems}{more}</aside>') if sidebar else ""
    used = {lead["id"], *(r["id"] for r in sidebar)}
    rest = [r for r in rows if r["id"] not in used][:6]
    latest = '<h2 class="section-rule">More from the paper</h2>' + cards(rest) if rest else ""
    flag = " · Breaking" if lead["breaking"] else ""
    content = f"""<div class="dateline">Latest edition <time datetime="{lead['published_at'][:10]}">{date_label(lead['published_at'], True)}</time></div>
<div class="splash"><article class="lead"><div class="section-name">{esc(CATEGORIES[lead['category']])}{flag}</div>
<h1><a href="{link(lead)}">{esc(lead['title'])}</a></h1><p class="deck">{esc(lead['summary'])}</p>
<div class="lead-foot"><small>By {esc(lead['byline'])}</small><a class="more" href="{link(lead)}">Read story →</a></div></article>
{aside}</div>{latest}"""
    return layout("Front page", content, "front")


def listing(rows, category, query, edition, day, days):
    title = {"breaking": "Breaking news", "archive": "Daily editions"}.get(edition, CATEGORIES.get(category, "Search results"))
    active = edition or category
    control = ""
    if edition == "archive":
        options = "".join(f'<option value="{d}"' + (" selected" if d == day else "") + f'>{date_label(d)}</option>' for d in days)
        if day and day not in days:
            options = f'<option selected value="{esc(day)}">{date_label(day)}</option>' + options
        if options:
            control = f"""<form class="archive" action="/" method="get"><input type="hidden" name="edition" value="archive">
<label><span id="edition-date-label">Edition date</span><select name="date" aria-labelledby="edition-date-label">{options}</select></label><button>View edition</button></form>"""
    desc = f'{len(rows)} {"story" if len(rows) == 1 else "stories"}'
    if query:
        desc += f' matching “{esc(query)}”'
    if day:
        desc += " · " + date_label(day)
    content = f'<div class="section-heading"><h1>{esc(title)}</h1>{control}<p>{desc}</p></div>'
    content += cards(rows) if rows else '<p class="empty">No published stories match. <a href="/">Return to the front page</a>.</p>'
    return layout(title, content, active, query)


def article(row, related):
    category = row["category"]
    flag = '<span class="flag">Breaking</span>' if row["breaking"] else ""
    paragraphs = "".join(f'<p>{esc(p)}</p>' for p in re.split(r'\n\s*\n', row["body"].strip()))
    other = [r for r in related if r["id"] != row["id"]][:3]
    after = '<h2 class="section-rule">From the same section</h2>' + cards(other) if other else ""
    content = f"""<article class="article"><div class="section-name"><a href="{query_url(category=category)}">{esc(CATEGORIES[category])}</a> {flag}</div>
<h1>{esc(row['title'])}</h1><p class="deck">{esc(row['summary'])}</p>
<div class="byline">By {esc(row['byline'])} <span>·</span> <time datetime="{row['published_at']}">{stamp(row)}</time></div>
<div class="copy">{paragraphs}</div><a class="more" href="/">← Front page</a></article>{after}"""
    return layout(row["title"], content, category)


def desk(rows, notice=""):
    trs = []
    for row in rows:
        status = row["status"].capitalize()
        flag = " · Breaking" if row["breaking"] and row["status"] == "published" else ""
        view = f'<a href="{link(row)}">Read</a>' if row["status"] == "published" else ""
        trs.append(f"""<tr><td><a href="/desk/edit/{esc(row['slug'])}">{esc(row['title'])}</a><small>{esc(row['byline'])}</small></td>
<td>{esc(CATEGORIES[row['category']])}</td><td>{status}{flag}</td><td>{view}</td></tr>""")
    alert = f'<p class="notice" role="status">{esc(notice)}</p>' if notice else ""
    content = f"""<div class="section-heading desk-head"><div><h1>Newsroom</h1><p>Write, edit and publish stories for the paper.</p></div>
<a class="button" href="/desk/new">Write a story</a></div>{alert}
<div class="table-scroll"><table><thead><tr><th>Story</th><th>Section</th><th>Status</th><th>Reader view</th></tr></thead>
<tbody>{''.join(trs)}</tbody></table></div>"""
    return layout("Newsroom", content)


def editor(row, token, slug=None, error=""):
    row = dict(row or {})
    title = "Edit story" if slug else "Write a story"
    action = "/desk/edit/" + esc(slug) if slug else "/desk/new"
    options = "".join(f'<option value="{k}"' + (" selected" if row.get("category") == k else "") +
                      f'>{v}</option>' for k, v in CATEGORIES.items())
    statuses = "".join(f'<option value="{k}"' + (" selected" if row.get("status", "draft") == k else "") +
                       f'>{k.capitalize()}</option>' for k in ("draft", "published"))
    checked = " checked" if str(row.get("breaking", "0")) == "1" else ""
    alert = f'<p role="alert" class="notice error">{esc(error)}</p>' if error else ""
    content = f"""<div class="section-heading"><a class="more" href="/desk">← Newsroom</a><h1>{title}</h1></div>{alert}
<form class="editor" method="post" action="{action}">
<input type="hidden" name="token" value="{esc(token)}"><input type="hidden" name="revision" value="{esc(row.get('revision',''))}">
<label>Headline<input name="title" maxlength="150" required value="{esc(row.get('title',''))}"></label>
<div class="pair"><label><span id="section-label">Section</span><select name="category" aria-labelledby="section-label">{options}</select></label>
<label>Byline<input name="byline" maxlength="80" required value="{esc(row.get('byline',''))}"></label></div>
<label>Summary<textarea rows="2" name="summary" maxlength="320" required>{esc(row.get('summary',''))}</textarea></label>
<label>Story text<textarea rows="9" name="body" maxlength="20000" aria-describedby="paragraph-help" required>{esc(row.get('body',''))}</textarea></label>
<small id="paragraph-help">Separate paragraphs with a blank line.</small>
<div class="pair"><label><span id="publication-label">Publication status</span><select name="status" aria-labelledby="publication-label">{statuses}</select></label>
<label class="check"><input type="checkbox" name="breaking" value="1"{checked}> Mark as breaking</label></div>
<button type="submit">Save story</button></form>"""
    return layout(title, content)


def problem(status, message):
    return layout(f"Error {status}", f'<div class="section-heading"><h1>{status}</h1><p>{esc(message)}</p>'
                  '<a class="more" href="/">← Front page</a></div>')
