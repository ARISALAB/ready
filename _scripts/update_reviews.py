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
# Ονόματα που δεν εμφανίζονται στο site (πεζά)
EXCLUDE = {"pandrosou garden"}
# Χωρίς φωτογραφία, μόνο το αρχικό τους σε χρυσό κύκλο (πεζά). Σβήσε ένα όνομα για να φανεί η εικόνα του.
NO_PHOTO = {"orfi1990", "εστιατοριο φλαμπουρο"}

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
           "one": "1 κριτική", "many": "{} κριτικές", "all": "Όλες στο Google", "write": "Γράψτε κριτική",
           "stars": "{} στα 5 αστέρια", "dec": ",", "tr": "", "reply": "Απάντηση ιδιοκτήτη",
           "more": "Περισσότερα", "less": "Λιγότερα", "prev": "Προηγούμενες", "next": "Επόμενες"},
    "en": {"eyebrow": "Google reviews", "title": "What people who worked with us say",
           "one": "1 review", "many": "{} reviews", "all": "See all on Google", "write": "Write a review",
           "stars": "{} out of 5 stars", "dec": ".", "tr": "translated from Greek", "reply": "Response from the owner",
           "more": "Read more", "less": "Show less", "prev": "Previous", "next": "Next"},
}
# Ίδια σχέδια με το widget μας (reviewsakron.netlify.app/widget.js)
GMARK = ('<svg class="rv-g" viewBox="0 0 48 48" role="img" aria-label="Google"><path fill="#4285F4" d="M45.1 24.5c0-1.6-.1-3.1-.4-4.5H24v8.5h11.8c-.5 2.8-2.1 5.1-4.4 6.7v5.5h7.1c4.2-3.8 6.6-9.5 6.6-16.2z"/>'
         '<path fill="#34A853" d="M24 46c5.9 0 10.9-2 14.5-5.3l-7.1-5.5c-2 1.3-4.5 2.1-7.4 2.1-5.7 0-10.5-3.8-12.2-9H4.5v5.7C8.1 41.1 15.5 46 24 46z"/>'
         '<path fill="#FBBC05" d="M11.8 28.3c-.4-1.3-.7-2.8-.7-4.3s.3-3 .7-4.3V14H4.5C3 17 2.2 20.4 2.2 24s.8 7 2.3 10l7.3-5.7z"/>'
         '<path fill="#EA4335" d="M24 10.7c3.2 0 6.1 1.1 8.4 3.3l6.3-6.3C34.9 4.2 29.9 2 24 2 15.5 2 8.1 6.9 4.5 14l7.3 5.7c1.7-5.2 6.5-9 12.2-9z"/></svg>')
ARROW = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="{}"/></svg>'


def stars(value, t, cls=""):
    label = t["stars"].format(f"{value:.1f}".replace(".0", "").replace(".", t["dec"]))
    return (f'<span class="rv-stars{cls}" role="img" aria-label="{label}">'
            f'<span class="rv-off">★★★★★</span><span class="rv-on" style="width:{value * 20:.0f}%">★★★★★</span></span>')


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


def photo(r):
    """Καθαρή φωτογραφία προφίλ Google (χωρίς το σηματάκι Local Guide), ή κενό."""
    url = str(r.get("photo") or "")
    if (r.get("author") or "").strip().lower() in NO_PHOTO or not url.startswith("https://lh3.googleusercontent.com/"):
        return ""
    return url.split("=")[0] + "=s192-c"


def item(r, lang, tr):
    t = T[lang]
    original = r["text"].strip()
    author = (r.get("author") or "").strip()
    text, text_lang, note = original, "el" if re.search("[α-ωΑ-Ω]", original) else "en", ""
    if lang == "en" and (author, original) in tr:
        text, text_lang, note = tr[(author, original)], "en", f"<span>{t['tr']}</span>"
    paras = "".join(f"<p>{html.escape(p.strip())}</p>" for p in re.split(r"\n+", text) if p.strip())
    when = ""
    try:
        d = datetime.fromisoformat(str(r.get("date"))[:10])
        when = f'<time datetime="{d:%Y-%m-%d}">{MONTHS[lang][d.month - 1]} {d.year}</time>'
    except ValueError:
        pass
    img = ""
    if photo(r):
        img = (f'<img src="{html.escape(photo(r))}" alt="" width="60" height="60" loading="lazy" '
               'decoding="async" referrerpolicy="no-referrer" onerror="this.remove()">')
    reply = ""
    if r.get("reply"):
        reply = f'<p class="rv-reply"><b>{t["reply"]}</b>{html.escape(str(r["reply"]).strip())}</p>'
    return (
        '<li class="rv-card"><div class="rv-by">'
        f'<span class="rv-photo"><span aria-hidden="true">{html.escape(author[:1].upper())}</span>{img}</span>'
        f'<p><span class="rv-name">{html.escape(author)}</span><span class="rv-meta">{when}{note}</span></p>{GMARK}</div>'
        f'{stars(float(r["stars"]), t)}'
        f'<blockquote class="rv-quote" lang="{text_lang}">{paras}</blockquote>'
        f'<button class="rv-more" type="button" aria-expanded="false" data-more="{t["more"]}" data-less="{t["less"]}" hidden>{t["more"]}</button>'
        f'{reply}</li>'
    )


def section(data, reviews, lang, tr):
    t = T[lang]
    total = int(data.get("total") or len(reviews))
    score = f'{float(data.get("rating") or 0):.1f}'.replace(".", t["dec"])
    count = t["one"] if total == 1 else t["many"].format(total)
    links = ""
    if link(data.get("newReviewUri")):
        links += f'<a class="btn btn-gold" href="{link(data["newReviewUri"])}" target="_blank" rel="noopener">{t["write"]}</a>'
    if link(data.get("mapsUri")):
        links += f'<a class="btn btn-ghost" href="{link(data["mapsUri"])}" target="_blank" rel="noopener">{t["all"]}</a>'
    return (
        f'{START}\n<link rel="stylesheet" href="/assets/reviews.css?v=3">\n'
        '<section class="reviews" id="reviews" aria-labelledby="reviews-h"><div class="wrap">'
        f'<h2 class="h2" id="reviews-h">{t["title"]}</h2>'
        f'<div class="rv-head"><div class="rv-score"><span class="rv-num">{score}</span><p><span class="rv-label">{t["eyebrow"]}</span>'
        f'{stars(float(data.get("rating") or 0), t, " rv-big")}<span class="rv-count">{count}</span></p></div>'
        f'<p class="rv-links">{links}</p></div>'
        f'<div class="rv-rail"><ul class="rv-track" tabindex="0" aria-labelledby="reviews-h">{"".join(item(r, lang, tr) for r in reviews)}</ul>'
        f'<button class="rv-nav rv-prev" type="button" aria-label="{t["prev"]}" hidden>{ARROW.format("M15 18l-6-6 6-6")}</button>'
        f'<button class="rv-nav rv-next" type="button" aria-label="{t["next"]}" hidden>{ARROW.format("M9 18l6-6-6-6")}</button></div>'
        f'</div></section>\n<script src="/assets/reviews.js?v=1" defer></script>\n{END}'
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
    # Οι νεότερες πρώτες· της ίδιας μέρας, πρώτα όσες έχουν φωτογραφία
    reviews.sort(key=lambda r: (str(r.get("date") or "")[:10], bool(photo(r))), reverse=True)
    reviews = reviews[:MAX]
    if not reviews:
        print("::warning::Δεν βρέθηκαν κριτικές. Τα αρχεία μένουν όπως είναι.")
        return
    tr = translations()
    write(os.path.join(ROOT, "index.html"), section(data, reviews, "el", tr))
    write(os.path.join(ROOT, "en", "index.html"), section(data, reviews, "en", tr))


if __name__ == "__main__":
    sys.exit(main())
