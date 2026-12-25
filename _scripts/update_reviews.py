#!/usr/bin/env python3
"""
Κριτικές Google -> κανονικό κείμενο στην αρχική (ελληνική και αγγλική).

Διαβάζει το reviewsakron.netlify.app/api/reviews και γράφει ανάμεσα στα σχόλια
AKRON-REVIEWS:START / END, ώστε να τις διαβάζουν η Google και τα AI χωρίς JavaScript.
Τρέχει από το .github/workflows/reviews.yml. Αν το API δεν απαντήσει, δεν αλλάζει τίποτα.
Μεταφράσεις για την αγγλική σελίδα: _scripts/reviews_en.json (όσες λείπουν μένουν στα ελληνικά).
"""
import html
import json
import os
import re
import sys
import urllib.request
from datetime import datetime

API = os.environ.get("REVIEWS_API", "https://reviewsakron.netlify.app/api/reviews")
CLIENT = "akron"
MIN_STARS = 5
MAX = 12
LONG = 220  # από τόσους χαρακτήρες και πάνω μπαίνει στη φαρδιά στήλη
# Ονόματα που δεν εμφανίζονται στο site (πεζά)
EXCLUDE = {"pandrosou garden"}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START, END = "<!-- AKRON-REVIEWS:START -->", "<!-- AKRON-REVIEWS:END -->"
ANCHOR = '<section class="trust"'

MONTHS = {
    "el": ["Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος",
           "Ιούλιος", "Αύγουστος", "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος"],
    "en": ["January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December"],
}
T = {
    "el": {"eyebrow": "Κριτικές Google", "title": "Τι λένε όσοι δούλεψαν μαζί μας",
           "one": "1 κριτική στο Google", "many": "{} κριτικές στο Google",
           "all": "Όλες οι κριτικές στο Google", "write": "Γράψτε κριτική",
           "stars": "{} στα 5 αστέρια", "dec": ",", "tr": ""},
    "en": {"eyebrow": "Google reviews", "title": "What people who worked with us say",
           "one": "1 review on Google", "many": "{} reviews on Google",
           "all": "See all reviews on Google", "write": "Write a review",
           "stars": "{} out of 5 stars", "dec": ".", "tr": "translated from Greek"},
}


def fetch():
    url = f"{API}?client={CLIENT}&max=50&min={MIN_STARS}&text=1"
    req = urllib.request.Request(url, headers={"User-Agent": "arakronservices.gr reviews sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def translations():
    try:
        with open(os.path.join(ROOT, "_scripts", "reviews_en.json"), encoding="utf-8") as f:
            return {(x["author"], x["original"].strip()): x["en"] for x in json.load(f)}
    except (OSError, ValueError, KeyError):
        return {}


def link(url):
    return html.escape(url) if str(url or "").startswith("https://") else ""


def item(r, lang, tr):
    t = T[lang]
    original = r["text"].strip()
    author = (r.get("author") or "").strip()
    text, text_lang, note = original, "el" if re.search("[α-ωΑ-Ω]", original) else "en", ""
    if lang == "en" and (author, original) in tr:
        text, text_lang, note = tr[(author, original)], "en", " · " + t["tr"]
    paras = "".join(f"<p>{html.escape(p.strip())}</p>" for p in re.split(r"\n+", text) if p.strip())
    when = ""
    try:
        d = datetime.fromisoformat(str(r.get("date"))[:10])
        when = f' · <time datetime="{d:%Y-%m-%d}">{MONTHS[lang][d.month - 1]} {d.year}</time>'
    except ValueError:
        pass
    n = int(r["stars"])
    return (
        f'<li class="rv-item{" rv-long" if len(original) >= LONG else ""}">'
        f'<blockquote class="rv-quote" lang="{text_lang}">{paras}</blockquote>'
        f'<p class="rv-by"><span class="rv-name">{html.escape(author)}</span>'
        f'<span class="rv-meta"><span class="rv-stars" role="img" aria-label="{t["stars"].format(n)}">{"★" * n}</span>'
        f" Google{when}{note}</span></p></li>"
    )


def section(data, reviews, lang, tr):
    t = T[lang]
    total = int(data.get("total") or len(reviews))
    score = f'{float(data.get("rating") or 0):.1f}'.replace(".", t["dec"])
    count = t["one"] if total == 1 else t["many"].format(total)
    links = ""
    if link(data.get("mapsUri")):
        links += f'<a class="btn btn-ghost" href="{link(data["mapsUri"])}" target="_blank" rel="noopener">{t["all"]}</a>'
    if link(data.get("newReviewUri")):
        links += f'<a class="rv-write" href="{link(data["newReviewUri"])}" target="_blank" rel="noopener">{t["write"]}</a>'
    return (
        f'{START}\n<link rel="stylesheet" href="/assets/reviews.css?v=1">\n'
        '<section class="reviews" id="reviews" aria-labelledby="reviews-h"><div class="wrap">'
        f'<div class="rv-head"><div><p class="eyebrow">{t["eyebrow"]}</p>'
        f'<h2 class="h2" id="reviews-h">{t["title"]}</h2></div>'
        f'<p class="rv-score"><span class="rv-num">{score}</span> <span class="rv-count">{count}</span></p></div>'
        f'<ul class="rv-list">{"".join(item(r, lang, tr) for r in reviews)}</ul>'
        f'<p class="rv-links">{links}</p></div></section>\n{END}'
    )


def write(path, block):
    with open(path, encoding="utf-8", newline="") as f:
        src = f.read()
    if START in src and END in src:
        new = re.sub(re.escape(START) + ".*?" + re.escape(END), lambda m: block, src, count=1, flags=re.S)
    elif ANCHOR in src:
        new = src.replace(ANCHOR, block + "\n" + ANCHOR, 1)
    else:
        print(f"::warning::{path}: δεν βρέθηκε θέση για τις κριτικές")
        return
    if new == src:
        print(f"Χωρίς αλλαγές: {path}")
        return
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(new)
    print(f"Ενημερώθηκε: {path}")


def main():
    try:
        data = fetch()
    except Exception as e:
        print(f"::warning::Το API κριτικών δεν απάντησε ({e}). Τα αρχεία μένουν όπως είναι.")
        return
    reviews = [r for r in (data.get("reviews") or [])
               if (r.get("stars") or 0) >= MIN_STARS and (r.get("text") or "").strip()
               and (r.get("author") or "").strip().lower() not in EXCLUDE]
    # Πρώτα οι αναλυτικές, μετά οι σύντομες· σε κάθε ομάδα οι νεότερες πρώτες
    reviews.sort(key=lambda r: str(r.get("date") or ""), reverse=True)
    reviews.sort(key=lambda r: len(r["text"].strip()) < LONG)
    reviews = reviews[:MAX]
    if not reviews:
        print("::warning::Δεν βρέθηκαν κριτικές. Τα αρχεία μένουν όπως είναι.")
        return
    tr = translations()
    write(os.path.join(ROOT, "index.html"), section(data, reviews, "el", tr))
    write(os.path.join(ROOT, "en", "index.html"), section(data, reviews, "en", tr))


if __name__ == "__main__":
    sys.exit(main())
