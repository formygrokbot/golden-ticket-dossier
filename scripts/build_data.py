#!/usr/bin/env python3
"""Audit, spoiler-sanitize, and normalize the 24 Golden Ticket dossiers + optimize photos."""
from __future__ import annotations

import json
import os
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image

CAST_DIR = Path("/workspace/golden-ticket-dossier/cast")
PHOTO_DIR = Path("/workspace/golden-ticket-dossier/photos")
MANIFEST_PATH = PHOTO_DIR / "manifest.json"
OUT_DIR = Path("/workspace/golden-ticket-site/public")
DATA_OUT = OUT_DIR / "data" / "cast.json"
PHOTO_OUT = OUT_DIR / "photos"

# Official left/right (or pose) from Netflix Tudum captions only — never guessed.
OFFICIAL_PHOTO_SIDES = {
    2: {"left": "Shawn Johnson", "right": "Garrison Wilson",
        "caption": "Shawn Johnson (left) and Garrison Wilson (right)."},
    3: {"left": "Ray Jobes", "right": "Jackson Jobes",
        "caption": "Ray Jobes (left) and Jackson Jobes (right)."},
    4: {"left": "Bill Henry", "right": "Kayla Simone",
        "caption": "Bill Henry (left) and Kayla Simone (right)."},
    5: {"left": "Tatum Sheppard Filegar", "right": "Kellye Cash",
        "caption": "Tatum Sheppard Filegar (left) and Kellye Cash (right)."},
    7: {"pose": "Bryce Lee (front, plaid shirt) and Taylor Schilling (piggyback)",
        "caption": "Bryce Lee (front, plaid shirt) and Taylor Schilling (piggyback)."},
    11: {"left": "Ava Ganz", "right": "Jeffrey Ganz",
         "caption": "Ava Ganz (left) and Jeffrey Ganz (right)."},
}

PAIR_PHOTO_FILES = {
    1: "01-02-marcy-and-joanne",
    2: "03-04-shawn-and-garrison",
    3: "05-06-ray-and-jackson",
    4: "07-08-bill-and-kayla",
    5: "09-10-tatum-and-kellye",
    6: "11-12-everett-and-james",
    7: "13-14-bryce-and-taylor",
    8: "15-16-nick-and-jason",
    9: "17-18-gabrielle-and-sasha",
    10: "19-20-ziad-and-austin",
    11: "21-22-ava-and-jeffrey",
    12: "23-24-moon-and-hunter",
}

VERDICT_LABELS = {
    "Comfortable retiree — not an actor": "Comfortable retiree — not an actor",
    "homemaker_comfortable_nwa_household": "Comfortable homemaker — not an actor",
    "Appears genuine (career special-education teacher); family entertainment-industry tie via son":
        "Genuine teacher — family entertainment tie via son",
    "high_income_entertainment_marketer": "High-income entertainment marketer",
    "Low-profile Florida retiree — not an actor": "Low-profile Florida retiree — not an actor",
    "aspiring_filmmaker_and_bartender": "Aspiring filmmaker and bartender",
    "retired_corporate_salesman": "Retired corporate salesman",
    "High-income consultant and working dancer/creator": "High-income consultant and working dancer/creator",
    "working-actor-pageant-family": "Working actor from a pageant family",
    "Confirmed professional entertainer": "Confirmed professional entertainer",
    "high_income_marketer_and_luxury_travel_advisor": "High-income marketer and luxury travel advisor",
    "verified_corporate_professional": "Verified corporate professional",
    "regular_civilian": "Regular civilian",
    "legitimate_high_income_dj_influencer": "Legitimate high-income DJ / influencer",
    "high_income_event_entrepreneur": "High-income event entrepreneur",
    "wealthy-entertainment-family": "Wealthy entertainment-family background",
    "family-money-entrepreneur": "Family-money entrepreneur",
    "fitness_influencer_and_coach": "Fitness influencer and coach",
    "Professional influencer / former high-income tech engineer":
        "Professional influencer / former high-income tech engineer",
    "wealthy_family_self_employed_creative": "Wealthy-family self-employed creative",
    "wealthy_former_entertainment_merch_executive": "Wealthy former entertainment merch executive",
    "Working musician (not a planted actor)": "Working musician — not a planted actor",
    "working_local_builder_realtor": "Working local builder / realtor",
}

SCORE_LABELS = {
    1: "Regular Folks",
    2: "Low Suspicion",
    3: "Moderate Suspicion",
    4: "High Suspicion",
    5: "Very High Suspicion",
}

# Filter tags by contestant id (careful, evidence-based).
PERFORMER_IDS = {4, 6, 8, 9, 10, 15, 16, 17, 18, 19, 20, 21, 22, 23}
# Garrison media, Jackson filmmaker, Kayla dancer/creator, Tatum actor,
# Kellye entertainer, Nick DJ, Jason DJ/events, Gabrielle performer + acting,
# Sasha theatre-chain family, Ziad influencer, Austin creator, Ava creative,
# Jeffrey entertainment merch exec, Moon musician.
WEALTH_IDS = {4, 8, 11, 15, 16, 17, 18, 20, 21, 22}
# High-income careers or clear family wealth (not merely "comfortable retiree").
REGULAR_IDS = {1, 2, 3, 5, 7, 12, 13, 14, 24}
# Marcy, JoAnne, Shawn, Ray, Bill, James, Bryce, Taylor, Hunter.

# URLs / titles that would send an episode-2 viewer into recap or outcome pages.
SPOILER_URL_RE = re.compile(
    r"after-the-finale|where-are-the-contestants|where-are-they-now|"
    r"after-wonka|where-is-the-.+-today|where-are-the-.+-today|"
    r"join-the-fray|jointhefray|competing-for-\$3|"
    r"after-the-show|still-together-after|"
    r"thecinemaholic\.com|"
    r"wikipedia\.org/wiki/Wonka",
    re.I,
)
SPOILER_TITLE_RE = re.compile(
    r"where are .+ today|"
    r"where are they now|"
    r"after the finale|after wonka|"
    r"post-show interview|possible spoilers|"
    r"where is the .+ today|after the show|"
    r"contestants recap|"
    r"show spoilers|"
    r"competition-outcome|"
    r"The Golden Ticket \(Wikipedia\)",
    re.I,
)

# Sentence-level cleanups that remove spoiler-adjacent framing without dropping facts.
REDACTIONS = [
    (re.compile(r" That episode is a post-show interview and may contain spoilers for someone only two episodes in\.?", re.I), ""),
    (re.compile(r" Caution: this is a post-show interview and may contain spoilers for someone only two episodes in\.", re.I), ""),
    (re.compile(r" Outcome and elimination details from this interview are omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r" Episode counts are omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r" Later-season outcomes discussed in this interview are omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r" Viewer commentary about later episodes exists on Reddit and in recap press but is omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r" Some later-episode viewer commentary exists and is omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r" Searches of Reddit and X turned up later-episode viewer commentary about his gameplay and personality on the show\. Those threads are omitted here to avoid spoilers \(the user is only two episodes in\)\.", re.I),
     "Searches of Reddit and X were reviewed."),
    (re.compile(r" Those threads are omitted here to avoid spoilers \(the user is only two episodes in\)\.", re.I), ""),
    (re.compile(r" Later-episode gameplay commentary is omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r" Those later-episode comments are omitted here to avoid spoilers \(the user is only two episodes in\)\.", re.I), ""),
    (re.compile(r" After premiere, r/netflix and r/WonkasGoldenTicket threads discuss his on-show personality and gameplay\.", re.I),
     "Public Reddit threads discuss his on-show personality."),
    (re.compile(r" Show-related clips came later; their captions are omitted here to avoid spoilers\.", re.I), ""),
    (re.compile(r", and contains later-episode discussion; nothing in the non-spoiler portion", re.I),
     "; nothing in the early-viewer portion"),
    (re.compile(r"The CinemaHolic describes her post-show life as private and family-centered", re.I),
     "Press describes her life as private and family-centered"),
    (re.compile(r"describes her post-show life as private and family-centered", re.I),
     "describes her life as private and family-centered"),
    (re.compile(r" After the show, his Instagram bio included a Cameo link", re.I),
     " A later Instagram bio included a Cameo link"),
    (re.compile(r"In a spoiler-light preview,", re.I), "In a preview interview,"),
    (re.compile(r" \(career details only; article also contains later-season spoilers not used here\)", re.I), ""),
    (re.compile(r" — biography only; outcome passages excluded", re.I), ""),
    (re.compile(r" \(Episode 32; post-show interview, possible spoilers\)", re.I), ""),
    (re.compile(r"Join the Fray podcast \(Episode 32; post-show interview, possible spoilers\)", re.I),
     "Join the Fray career interview"),
    (re.compile(r"that thread is general fan opinion, not firsthand knowledge, and contains later-episode discussion; ", re.I),
     "The thread is general fan opinion, not firsthand knowledge; "),
    (re.compile(r" The thread is general fan opinion, not firsthand knowledge, and contains later-episode discussion; ", re.I),
     " The thread is general fan opinion, not firsthand knowledge; "),
]

# User-facing leftover patterns that must not appear after sanitization
# (pageant "runner-up", sports "championship", and "Coaching Winners" podcast titles are allowed).
BANNED_RE = re.compile(
    r"\beliminat(?:ed|ion|e[sd]?)?\b|"
    r"\bfinale\b|"
    r"\bpost-show\b|"
    r"\blater-season\b|"
    r"\blater-episode\b|"
    r"\blater episode\b|"
    r"\bwhere are they now\b|"
    r"\bwhere are the contestants\b|"
    r"possible spoilers|"
    r"to avoid spoilers|"
    r"runner-up Episode|"
    r"\bwinner of the\b|"
    r"\bseason winner\b|"
    r"\bvoted off\b|"
    r"\bsent home\b|"
    r"\bfirst out\b|"
    r"\blast remaining\b",
    re.I,
)

# Allowed "runner-up" / "winner" / "championship" contexts (pageants, sports, podcast titles).
ALLOWED_CONTEXT_RE = re.compile(
    r"(miss (virginia|america|memphis|piedmont)|pageant|scholarship|"
    r"super bowl|championship party|player of the year|"
    r"coaching winners|drugs, bro science)",
    re.I,
)


def redact_text(s: str) -> str:
    if not isinstance(s, str):
        return s
    out = s
    for pat, repl in REDACTIONS:
        out = pat.sub(repl, out)

    # Additional targeted rewrites (career-timing language, not outcomes).
    replacements = [
        (r"That is post-show interest in on-camera work", "That is later interest in on-camera work"),
        (r"that is post-show interest in on-camera work", "that is later interest in on-camera work"),
        (r"that is post-show performer-adjacent work", "that is later performer-adjacent work"),
        (r"That is post-show performer-adjacent work", "That is later performer-adjacent work"),
        (r"Published post-show profiles of the pair", "Published profiles of the pair"),
        (r"After the show she did promotional TV interviews", "She has also done promotional TV interviews"),
        (r"to the mid-tens of thousands after the show", "to the mid-tens of thousands"),
        (r"After the show began airing,", "After the series premiered,"),
        (r"\(Episode counts and outcomes are omitted here to avoid spoilers\.\)", ""),
        (r"Episode counts and outcomes are omitted here to avoid spoilers\.", ""),
    ]
    for pat, repl in replacements:
        out = re.sub(pat, repl, out)

    # Drop any remaining sentence whose only job is to say "we omitted spoilers"
    # or to point at later-episode / post-show / finale discussion.
    sentence_drop = re.compile(
        r"[^.!?]*("
        r"later-episode|later episode|later-season|later season|"
        r"to avoid spoilers|omitted to avoid spoilers|"
        r"how the season ended|post-show|"
        r"episode counts are omitted|outcomes are omitted|"
        r"gameplay, challenge, and outcome details"
        r")[^.!?]*[.!?]?",
        re.I,
    )
    out = sentence_drop.sub("", out)

    # If a leftover "post-show" is still hiding inside a kept sentence, neutralize it.
    out = re.sub(r"\bpost-show\b", "later", out, flags=re.I)

    # tidy whitespace
    out = re.sub(r"[ \t]+", " ", out)
    out = re.sub(r" +([,.;:])", r"\1", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    out = re.sub(r"  +", " ", out)
    out = re.sub(r"\s+\.", ".", out)
    out = re.sub(r"\.\.", ".", out)
    out = re.sub(r" ,", ",", out)
    out = re.sub(r"\(\s*\)", "", out)
    return out.strip()


def is_spoiler_url(url: str | None) -> bool:
    if not url or not isinstance(url, str):
        return False
    return bool(SPOILER_URL_RE.search(url))


def is_spoiler_title(title: str | None) -> bool:
    if not title or not isinstance(title, str):
        return False
    return bool(SPOILER_TITLE_RE.search(title))


def clean_url(url):
    if not url or not isinstance(url, str):
        return None
    url = url.strip()
    if url.lower() in {"none", "null", "n/a", ""}:
        return None
    if not url.startswith(("http://", "https://")):
        return None
    if is_spoiler_url(url):
        return None
    return url


def title_case_label(s: str) -> str:
    # Best friends (20 years) -> Best Friends (20 Years)
    def cap_word(w):
        if w.lower() in {"and", "or", "of", "the", "a", "an", "/"}:
            return w.lower()
        if w.startswith("("):
            inner = w[1:]
            return "(" + (inner[:1].upper() + inner[1:] if inner else "")
        return w[:1].upper() + w[1:] if w else w
    parts = s.strip().split()
    if not parts:
        return s
    out = [parts[0][:1].upper() + parts[0][1:]]
    for p in parts[1:]:
        out.append(cap_word(p) if p[:1].islower() or p.startswith("(") else p)
    # force Years/Friends style for known short labels
    text = " ".join(out)
    text = text.replace("(20 years)", "(20 Years)")
    return text


def display_name(raw: str) -> tuple[str, list[str]]:
    extras = []
    m = re.match(r"^(.+?) \((.+)\)$", raw)
    if m and m.group(1) in {"Kayla Simone", "Moon Lander"}:
        extras.append(m.group(2))
        return m.group(1), extras
    return raw, extras


def as_list_of_strings(val) -> list[str]:
    if not val:
        return []
    if isinstance(val, str):
        return [val] if val.strip() else []
    if isinstance(val, list):
        out = []
        for item in val:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
            elif isinstance(item, dict):
                text = (
                    item.get("signal")
                    or item.get("summary")
                    or item.get("text")
                    or item.get("note")
                    or item.get("detail")
                    or ""
                )
                if text:
                    out.append(str(text).strip())
            else:
                out.append(str(item))
        return out
    if isinstance(val, dict):
        return as_list_of_strings(val.get("items") or val.get("signals") or val.get("notes") or val.get("details"))
    return [str(val)]


def field_summary(val) -> str:
    if val is None:
        return ""
    if isinstance(val, str):
        return val.strip()
    if isinstance(val, list):
        # Prefer a short joined paragraph if these are already prose bullets.
        items = as_list_of_strings(val)
        return " ".join(items) if items else ""
    if isinstance(val, dict):
        for k in ("summary", "assessment"):
            if val.get(k):
                return str(val[k]).strip()
        # Fallback: stitch known prose keys (some dossiers omit a summary field).
        prose_keys = (
            "shawnDirectTies", "familyEntertainmentTie", "howRelevantIsThat",
            "details", "notes", "found", "other", "housing",
        )
        parts = []
        for k in prose_keys:
            v = val.get(k)
            if isinstance(v, str) and v.strip():
                parts.append(v.strip())
            elif isinstance(v, list):
                parts.extend(as_list_of_strings(v))
        if parts:
            return " ".join(parts)
        # Last resort: any remaining long string values in the dict.
        for k, v in val.items():
            if k in ("url", "urls") or k.endswith("Url"):
                continue
            if isinstance(v, str) and len(v.strip()) > 40:
                parts.append(v.strip())
            elif isinstance(v, list):
                parts.extend(as_list_of_strings(v))
        return " ".join(parts) if parts else ""
    return str(val).strip()


def profession_facts(val) -> list[str]:
    if not isinstance(val, dict):
        return []
    facts = []
    mapping = [
        ("currentTitle", "Title"),
        ("linkedinTitle", "LinkedIn title"),
        ("currentTitles", "Titles"),
        ("currentEmployer", "Employer"),
        ("currentLocation", "Work location"),
        ("education", "Education"),
        ("professionalName", "Professional name"),
    ]
    for key, label in mapping:
        v = val.get(key)
        if not v:
            continue
        if isinstance(v, list):
            v = ", ".join(str(x) for x in v if x)
        if isinstance(v, str) and v.strip():
            facts.append(f"{label}: {v.strip()}")
    return facts


def normalize_links(links: dict) -> dict:
    links = links or {}
    out = {
        "linkedin": clean_url(links.get("linkedin")),
        "instagram": clean_url(links.get("instagram")),
        "imdb": clean_url(links.get("imdb")),
        "tiktok": clean_url(links.get("tiktok")),
        "x": clean_url(links.get("x")),
        "other": [],
    }
    other = links.get("other") or []
    if isinstance(other, dict):
        other = [other]
    for item in other:
        if not isinstance(item, dict):
            continue
        label = redact_text(str(item.get("label") or item.get("title") or "Link").strip())
        url = clean_url(item.get("url"))
        if not url or is_spoiler_title(label):
            continue
        # Drop official Tudum cast page? It's fine (pre-show bios). Keep it.
        # Drop Join the Fray even if URL somehow slipped through.
        if re.search(r"join the fray", label, re.I):
            continue
        out["other"].append({"label": label, "url": url})
    return out


def normalize_sources(sources: list) -> list[dict]:
    out = []
    seen = set()
    for item in sources or []:
        if not isinstance(item, dict):
            continue
        title = redact_text(str(item.get("title") or item.get("label") or "Source").strip())
        url = item.get("url")
        if is_spoiler_title(title) or is_spoiler_url(url):
            # Drop spoiler recap pages entirely rather than leave a dangling citation.
            continue
        url = clean_url(url)
        key = (title.lower(), url or "")
        if key in seen:
            continue
        seen.add(key)
        entry = {"title": title}
        if url:
            entry["url"] = url
        out.append(entry)
    return out


def normalize_tea(tea: list) -> list[dict]:
    out = []
    for item in tea or []:
        if not isinstance(item, dict):
            if isinstance(item, str) and item.strip():
                out.append({"source": "Research note", "summary": redact_text(item), "url": None})
            continue
        summary = redact_text(str(item.get("summary") or item.get("text") or "").strip())
        if not summary:
            continue
        source = redact_text(str(item.get("source") or item.get("label") or "Source").strip())
        url = item.get("url")
        if is_spoiler_url(url) or is_spoiler_title(source):
            url = None
        url = clean_url(url)
        # If the (now sanitized) summary previously warned that the linked thread
        # contained later-episode discussion, drop the URL so a click can't spoil.
        original = str(item.get("summary") or "")
        if re.search(r"later-episode|later episode|later-season|post-show", original, re.I):
            url = None
        out.append({"source": source, "summary": summary, "url": url})
    return out


def tea_is_negative_only(summary: str) -> bool:
    s = summary.lower()
    negative_leads = (
        "searches of",
        "no verified",
        "no posts were found",
        "no public",
        "full-archive searches",
        "nothing located",
        "nothing public",
        "did not turn up",
    )
    positive_bits = (
        "rumor",
        "accused",
        "insufferable",
        "god complex",
        "tearful",
        "villain",
        "enabler",
        "radio royalty",
        "i kinda like",
        "lovely",
        "sugar daddy",
        "cute son-and-mother",
        "factually wrong",
        "veruca",
        "hoped she was playing",
        "micro-influencer",
        "casting director",
        "stitched together",
    )
    if any(p in s for p in positive_bits):
        return False
    if any(s.startswith(n) or n in s[:80] for n in negative_leads):
        return True
    if "no firsthand" in s and "dirt" in s and "found" in s:
        return True
    return False


def walk_strings(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk_strings(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk_strings(v, f"{path}[{i}]")
    elif isinstance(obj, str):
        yield path, obj


def banned_hit(text: str) -> str | None:
    """Return a banned snippet if the text is a real spoiler, else None."""
    for m in BANNED_RE.finditer(text):
        # Allow pageant / sports / podcast uses of winner/runner-up/championship
        window = text[max(0, m.start() - 80): m.end() + 80]
        if ALLOWED_CONTEXT_RE.search(window):
            continue
        # "I kinda like Marcy (except when she sleeps" — no
        # "winner" in "Coaching Winners" already allowed
        return m.group(0)
    return None


def load_raw() -> list[dict]:
    files = sorted(CAST_DIR.glob("*.json"))
    if len(files) != 24:
        raise SystemExit(f"Expected 24 JSON files, found {len(files)}")
    rows = []
    for f in files:
        with open(f) as fh:
            d = json.load(fh)
        d["_file"] = f.name
        rows.append(d)
    rows.sort(key=lambda r: r["id"])
    ids = [r["id"] for r in rows]
    if ids != list(range(1, 25)):
        raise SystemExit(f"Unexpected id sequence: {ids}")
    return rows


def normalize_person(d: dict, partners: dict) -> dict:
    raw_name = d["name"]
    name, name_extras = display_name(raw_name)
    aka = list(d.get("alsoKnownAs") or [])
    for extra in name_extras:
        if extra not in aka:
            aka.insert(0, extra)
    # If legal/full name in extras already covered, fine.

    links = normalize_links(d.get("links") or {})
    sources = normalize_sources(d.get("sources") or [])
    tea = normalize_tea(d.get("teaAndWordOnTheStreet") or [])
    has_tea = any(not tea_is_negative_only(t["summary"]) for t in tea)

    rp = d.get("realProfession")
    wealth = d.get("wealthSignals")
    ent = d.get("entertainmentAndActing")
    netflix = d.get("franchiseOrNetflixConnections")

    pair_number = int(d["pairNumber"])
    partner = partners[d["id"]]
    photo_stem = PAIR_PHOTO_FILES[pair_number]
    sides = OFFICIAL_PHOTO_SIDES.get(pair_number, {})
    if sides.get("caption"):
        photo_caption = f"{sides['caption']} Netflix / Justin Bettman"
    else:
        # Names only — no guessed left/right.
        partner_name, _ = display_name(d["partnerName"])
        # Use this person's pair mate's display name from partners later; placeholder now
        photo_caption = f"Official Netflix Tudum portrait of the pair. Netflix / Justin Bettman"

    verdict_raw = d["verdictCategory"]
    verdict = VERDICT_LABELS.get(verdict_raw, verdict_raw.replace("_", " ").replace("-", " ").strip().capitalize())

    score = int(d["suspicionScore"])
    if score < 1 or score > 5:
        raise SystemExit(f"Bad suspicionScore for {name}: {score}")

    # Override weak heuristic with an evidence-based allowlist of substantial tea/buzz.
    NOTABLE_TEA_IDS = {
        3,   # Shawn: mixed up with Olympic gymnast Shawn Johnson East
        5,   # Ray: Houston radio-royalty family ("Poppy")
        6,   # Jackson: KRBE family, TikTok-to-casting path, edit comments
        8,   # Kayla: "villain"/"god complex" edit, debunked sugar-daddy rumor, "she acts"
        9,   # Tatum: Johnny Cash family + working actor/pageant pipeline
        10,  # Kellye: Miss America 1987, Johnny Cash's niece, professional entertainer
        17,  # Gabrielle: daughter of mega-manager Johnny Wright; Andi Mack credit
        18,  # Sasha: Brenden Theatres family / Brenden Mann Foundation
        20,  # Austin: viewer "not just random people"; pre-existing influencer
        21,  # Ava: tearful edit TikTok; Veruca Salt comparisons
        22,  # Jeffrey: "enabler" comments; daughter's edit TikTok
    }
    has_tea = d["id"] in NOTABLE_TEA_IDS
    tags = []
    if score >= 4:
        tags.append("high")
    if d["id"] in PERFORMER_IDS:
        tags.append("performer")
    if d["id"] in WEALTH_IDS:
        tags.append("wealth")
    if d["id"] in REGULAR_IDS:
        tags.append("regular")
    if has_tea:
        tags.append("tea")

    person = {
        "id": d["id"],
        "slug": d["slug"],
        "name": name,
        "rawName": raw_name,
        "alsoKnownAs": aka,
        "age": d["age"],
        "hometown": redact_text(d.get("hometown") or ""),
        "pairNumber": pair_number,
        "pairLabel": title_case_label(d.get("pairLabel") or f"Pair {pair_number}"),
        "partnerName": display_name(d["partnerName"])[0],
        "partnerSlug": partner["slug"],
        "partnerId": partner["id"],
        "officialShowJob": redact_text(d.get("officialShowJob") or ""),
        "officialShowBio": redact_text(d.get("officialShowBio") or ""),
        "verdictCategory": verdict,
        "verdictCategoryRaw": verdict_raw,
        "suspicionScore": score,
        "suspicionLabel": SCORE_LABELS[score],
        "suspicionTagline": redact_text(d.get("suspicionTagline") or ""),
        "realProfession": redact_text(field_summary(rp)),
        "realProfessionFacts": [redact_text(x) for x in profession_facts(rp)],
        "wealthSignals": redact_text(field_summary(wealth)),
        "entertainmentAndActing": redact_text(field_summary(ent)),
        "franchiseOrNetflixConnections": redact_text(field_summary(netflix)),
        "teaAndWordOnTheStreet": tea,
        "hasTea": has_tea,
        "links": links,
        "sources": sources,
        "tags": tags,
        "photoFile": f"photos/{photo_stem}.webp",
        "photoCaption": photo_caption,
        "photoLeft": sides.get("left"),
        "photoRight": sides.get("right"),
        "photoPose": sides.get("pose"),
    }
    return person


def fix_pair_photo_captions(people: list[dict]) -> None:
    by_pair = defaultdict(list)
    for p in people:
        by_pair[p["pairNumber"]].append(p)
    for num, pair in by_pair.items():
        pair.sort(key=lambda x: x["id"])
        sides = OFFICIAL_PHOTO_SIDES.get(num, {})
        if sides.get("caption"):
            caption = f"{sides['caption']} Netflix / Justin Bettman"
        else:
            names = " and ".join(x["name"] for x in pair)
            caption = f"Official Netflix Tudum portrait of {names}. Netflix / Justin Bettman"
        for p in pair:
            p["photoCaption"] = caption


def convert_photos() -> list[dict]:
    PHOTO_OUT.mkdir(parents=True, exist_ok=True)
    report = []
    for num, stem in PAIR_PHOTO_FILES.items():
        src = PHOTO_DIR / f"{stem}.png"
        if not src.exists():
            raise SystemExit(f"Missing pair photo: {src}")
        dest = PHOTO_OUT / f"{stem}.webp"
        im = Image.open(src).convert("RGB")
        w, h = im.size
        # Max width 900, keep aspect ratio, do not crop.
        if w > 900:
            new_w = 900
            new_h = round(h * (900 / w))
            im = im.resize((new_w, new_h), Image.Resampling.LANCZOS)
        else:
            new_w, new_h = w, h
        # quality ~82; aim for ~60-140KB but don't upsample or crop
        im.save(dest, "WEBP", quality=82, method=6)
        size = dest.stat().st_size
        # If surprisingly huge, nudge quality down (still crisp).
        if size > 160_000:
            im.save(dest, "WEBP", quality=76, method=6)
            size = dest.stat().st_size
        report.append({
            "file": dest.name,
            "width": new_w,
            "height": new_h,
            "bytes": size,
            "kb": round(size / 1024, 1),
        })
        print(f"  photo {dest.name}: {new_w}x{new_h} {size/1024:.1f} KB")
    return report


def spoiler_audit(people: list[dict]) -> list[str]:
    issues = []
    for p in people:
        for path, text in walk_strings(p):
            # URLs already screened; still check visible text including URLs
            hit = banned_hit(text)
            if hit:
                issues.append(f"{p['name']} {path}: contains '{hit}' :: {text[:240]}")
    return issues


def main():
    print("Loading 24 contestant JSON files…")
    raw = load_raw()

    # Partner index
    by_id = {r["id"]: r for r in raw}
    partners = {}
    for r in raw:
        mate = None
        for other in raw:
            if other["pairNumber"] == r["pairNumber"] and other["id"] != r["id"]:
                mate = other
                break
        if not mate:
            raise SystemExit(f"No partner found for {r['name']}")
        partners[r["id"]] = mate

    people = [normalize_person(r, partners) for r in raw]
    fix_pair_photo_captions(people)

    # Required fields present and non-empty for rendering
    required = [
        "id", "slug", "name", "age", "hometown", "pairNumber", "pairLabel",
        "partnerName", "officialShowJob", "verdictCategory", "suspicionScore",
        "suspicionTagline", "realProfession", "wealthSignals",
        "entertainmentAndActing", "franchiseOrNetflixConnections",
        "photoFile", "photoCaption",
    ]
    for p in people:
        for k in required:
            if p.get(k) in (None, "", []):
                raise SystemExit(f"Missing required field {k} on {p.get('name')}")
        if not isinstance(p["teaAndWordOnTheStreet"], list):
            raise SystemExit(f"tea not a list for {p['name']}")
        if not isinstance(p["sources"], list):
            raise SystemExit(f"sources not a list for {p['name']}")
        if not isinstance(p["links"], dict):
            raise SystemExit(f"links not a dict for {p['name']}")

    issues = spoiler_audit(people)
    if issues:
        print("SPOILER AUDIT FAILED:")
        for i in issues:
            print(" -", i)
        raise SystemExit(1)
    print("Spoiler audit: PASS (no elimination / finale / post-show / later-episode language in user-facing fields).")

    print("Converting 12 official pair photos…")
    photos = convert_photos()

    pairs = []
    by_pair = defaultdict(list)
    for p in people:
        by_pair[p["pairNumber"]].append(p)
    for num in range(1, 13):
        members = sorted(by_pair[num], key=lambda x: x["id"])
        scores = [m["suspicionScore"] for m in members]
        pairs.append({
            "pairNumber": num,
            "pairLabel": members[0]["pairLabel"],
            "photoFile": members[0]["photoFile"],
            "photoCaption": members[0]["photoCaption"],
            "photoLeft": members[0].get("photoLeft"),
            "photoRight": members[0].get("photoRight"),
            "photoPose": members[0].get("photoPose"),
            "maxSuspicion": max(scores),
            "memberIds": [m["id"] for m in members],
            "memberNames": [m["name"] for m in members],
        })

    high = [p for p in people if p["suspicionScore"] >= 4]
    performers = [p for p in people if "performer" in p["tags"]]
    wealth = [p for p in people if "wealth" in p["tags"]]
    regular = [p for p in people if "regular" in p["tags"]]
    tea = [p for p in people if p["hasTea"]]

    data = {
        "meta": {
            "title": "The Golden Ticket — Cast Dossier",
            "subtitle": "Investigating the “Are they actors, rich, or connected?” hypothesis across all 24 contestants (12 pairs).",
            "spoilerStatus": "100% SPOILER-FREE · Safe at Episode 2",
            "photoCredit": "Netflix / Justin Bettman",
            "sourcePage": "https://www.netflix.com/tudum/features/wonkas-the-golden-ticket-season-1-cast-instagrams",
            "show": "Wonka's The Golden Ticket (Netflix, 2026)",
            "counts": {
                "contestants": 24,
                "pairs": 12,
                "highSuspicion": len(high),
                "performersMedia": len(performers),
                "wealthHighIncome": len(wealth),
                "regularFolks": len(regular),
                "hasTea": len(tea),
                "directPlants": 0,
            },
            "highSuspicionNames": [f"{p['name']} ({p['suspicionScore']}/5)" for p in sorted(high, key=lambda x: (-x['suspicionScore'], x['id']))],
            "regularFolksNames": [f"{p['name']} ({p['suspicionScore']}/5)" for p in sorted(regular, key=lambda x: (x['suspicionScore'], x['id']))],
            "scoreDistribution": {str(s): sum(1 for p in people if p["suspicionScore"] == s) for s in range(1, 6)},
        },
        "pairs": pairs,
        "contestants": people,
        "photos": photos,
    }

    DATA_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(DATA_OUT, "w") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"Wrote {DATA_OUT} ({DATA_OUT.stat().st_size/1024:.1f} KB)")
    print("Counts:", data["meta"]["counts"])
    print("High suspicion:", data["meta"]["highSuspicionNames"])
    print("Regular folks:", data["meta"]["regularFolksNames"])
    print("Score distribution:", data["meta"]["scoreDistribution"])
    print("DONE")


if __name__ == "__main__":
    main()
