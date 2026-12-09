#!/usr/bin/env python3
"""Build events.json for the website from the church Google Calendar.

Usage: python3 tools/build_events.py <calendar.json> [<more pages.json> ...]
Each input file is the JSON returned by the Google Calendar connector's list_events
(for calendar lentonslanebaptistchurch@gmail.com), containing an "events" list.
Writes events.json in the repository root and prints a summary. Events it does not
recognise are included as special events and listed under "CHECK" in the summary.
"""
import json, re, sys, os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

LON = ZoneInfo("Europe/London")
# Calendar entries that are private hall bookings or building jobs: never shown.
HIDE = ["maintenance", "karate", "acupuncture", "little legends", "slimming", "party", "private", "booking", "cleaning", "meeting"]
# Weekly groups already shown on the "What's on this week" noticeboard: not repeated in "Coming up".
WEEKLY = ["toddlers", "stay and play", "stay & play", "little acorns", "lights on", "punjabi"]
NAMES = {"r.hanger": "Ralph Hanger", "r hanger": "Ralph Hanger", "b.keegan": "Barry Keegan", "b keegan": "Barry Keegan",
         "s.cunningham": "Susan Cunningham", "s cunningham": "Susan Cunningham", "w sidhu": "William Sidhu", "w.sidhu": "William Sidhu",
         "d.rhodes": "David Rhodes", "d rhodes": "David Rhodes", "l.wade": "Les Wade", "l wade": "Les Wade",
         "r.gadsby": "Roger Gadsby", "r gadsby": "Roger Gadsby", "d.lane": "Duncan Lane", "d lane": "Duncan Lane",
         "a.brown": "Alan Brown", "a brown": "Alan Brown", "d.depledge": "David Depledge", "d depledge": "David Depledge"}

def who(raw):
    raw = raw.strip(" -–").strip()
    if not raw: return ""
    k = raw.lower().replace(". ", ".")
    if k in NAMES: return NAMES[k]
    return " ".join(w.capitalize() if w.isupper() or w.islower() else w for w in raw.split())

def when(x):
    if "dateTime" in x: return datetime.fromisoformat(x["dateTime"].replace("Z", "+00:00")).astimezone(LON), False
    return datetime.fromisoformat(x["date"]).replace(tzinfo=LON), True

def tidy(s):
    s = s.strip(" -–")
    return s[:1].upper() + s[1:].lower() if s.isupper() else s

events = []
for path in sys.argv[1:]:
    data = json.load(open(path))
    events += data.get("events", data.get("items", []))

now = datetime.now(LON)
out, check, seen = [], [], set()
for e in events:
    if e.get("status") == "cancelled" or e.get("visibility") == "private": continue
    title = (e.get("summary") or "").strip()
    low = title.lower()
    if not title or any(h in low for h in HIDE): continue
    if any(w in low for w in WEEKLY): continue
    st, allday = when(e["start"]); en, _ = when(e["end"])
    if en < now: continue
    key = (title, st.isoformat())
    if key in seen: continue
    seen.add(key)
    m = re.match(r"^\s*sunday service\s*-?\s*(.*)$", title, re.I)
    if m:
        item = {"kind": "sunday", "title": "Sunday service", "who": who(m.group(1))}
    elif st.month == 12 and st.day == 25 and "service" in low:
        item = {"kind": "special", "title": "Christmas Day service", "who": who(re.sub(r"(?i).*service", "", title))}
    else:
        parts = re.split(r"\s*-\s*", title, maxsplit=1)
        nice = tidy(parts[0])
        person = who(parts[1]) if len(parts) > 1 and re.search(r"[a-z]", parts[1], re.I) and not re.search(r"\d", parts[1]) else ""
        item = {"kind": "special", "title": nice, "who": person}
        if not re.search(r"(?i)christmas|easter|harvest|carol|service|fete|lunch|supper|songs|church", title):
            check.append(f"{st:%a %d %b} {title}")
    item.update({"date": st.strftime("%Y-%m-%d"), "start": "" if allday else st.strftime("%H:%M"),
                 "end": "" if allday else en.strftime("%H:%M"), "note": (e.get("description") or "").strip()[:200]})
    out.append(item)

out.sort(key=lambda i: (i["date"], i["start"]))
res = {"updated": now.strftime("%Y-%m-%d"), "events": out}
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
target = os.path.join(root, "events.json")
try:
    old = [i for i in json.load(open(target))["events"] if i["date"] >= now.strftime("%Y-%m-%d")]
except Exception:
    old = None
if old == out:
    print("NO CHANGE: upcoming events are the same as on the website, events.json left as it is.")
    sys.exit(0)
with open(target, "w") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
for i in out: print(i["date"], i["start"], i["kind"], i["title"], "|", i["who"])
print(f"{len(out)} events written to events.json")
if check: print("CHECK (unrecognised, shown as special events):", *check, sep="\n  ")
