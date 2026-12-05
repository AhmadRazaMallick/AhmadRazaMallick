# News Portal

**Academic project year: 2023.** This repository contains a runnable reconstruction of the college project, prepared for publication in December 2026.

The Northbridge Post is a campus newspaper web application built with Python and SQLite. Readers can browse daily editions, follow breaking stories, search the paper and read full articles. A local newsroom lets an editor draft, revise and publish stories.

## Example output

### Newspaper front page

The sample edition for **20 November 2023** features *The library after five*. The breaking desk and section links let readers browse the rest of the paper.

![The Northbridge Post front page with the lead story, breaking headlines and section navigation](screenshots/front-page.png)

### Full article

Selecting **Read story** opens the headline, byline, publication time and full article text.

![The library after five opened in the article reader, showing the byline and complete story](screenshots/article-view.png)

## Run on your laptop

Install **Python 3.10 or later**. Open a terminal inside `academic-projects/2023-news-portal`.

**Windows**

```text
py -3 app.py
```

**macOS or Linux**

```text
python3 app.py
```

Open **http://127.0.0.1:8000**. The first launch creates the database with seven fictional stories across three sample editions. All dependencies are included in the Python standard library. Leave the terminal open while you use the portal. Press **Ctrl+C** to stop it.

If port 8000 is busy, add `--port 8001` to the launch command and open the address printed in the terminal. To choose a database location, add `--db path/to/news.sqlite3`.

## Read the paper

| Reader feature | Example |
| --- | --- |
| Front page | Open **The library after five** and read the complete lead story. |
| Sections | Browse Campus, Technology, Culture or Sports. |
| Breaking news | Open **Breaking** for published stories flagged by the newsroom. |
| Daily archive | Open **Archive**, choose **19 November 2023** and select **View edition** to see that day’s two stories. |
| Search | Search for **keyboards** to find the repair café article. |

## Publish a story

1. Open **Newsroom → Write a story**. Enter a headline, section, byline, summary and story text.
2. Leave **Publication status** on **Draft** and select **Save story**. The draft appears in the newsroom.
3. Click its headline in the newsroom, set the status to **Published**, optionally select **Mark as breaking**, and save again.
4. Open the reader view. Published articles appear in their section and in the edition for their first publication date in UTC.
5. Edit the headline and reopen the same reader URL. The permalink stays stable. Returning an article to **Draft** removes it from public reading pages.

The server listens on your own computer. The newsroom is designed for one trusted local operator. The demonstration newspaper, its contributors and the seeded reporting are fictional.

## Implementation

| File | Responsibility |
| --- | --- |
| `app.py` | Reader and editor routes, local server and form handling. |
| `newsroom.py` | Database initialisation, searches, story revisions and publication. |
| `views.py`, `static/press.css` | Server-rendered pages and responsive newspaper layout. |
| `sample_stories.json` | Original demonstration copy for the first launch. |
| `data/news.sqlite3` | Local database created at startup and excluded from Git. |
| `tests/test_portal.py` | HTTP regression tests against a temporary SQLite database. |

Restarting reopens the existing database. Saving a stale edit raises a conflict and preserves the other editor’s version. Story dates and archive boundaries use UTC.

## Run the tests

From the project directory on Windows:

```text
py -3 -m unittest discover -s tests -v
```

On macOS or Linux:

```text
python3 -m unittest discover -s tests -v
```

The suite checks category and keyword filters, breaking and daily editions, draft visibility, publication, stable and distinct permalinks, conflicting edits, validation and persistence across restarts.
