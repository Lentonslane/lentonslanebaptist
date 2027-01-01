#!/usr/bin/env python3
"""Build events.json for the website from the church Google Calendar.

Usage: python3 tools/build_events.py <calendar.json> [<more pages.json> ...]
Each input file is the JSON returned by the Google Calendar connector's list_events
(for calendar lentonslanebaptistchurch@gmail.com), containing an "events" list.

Writes events.json in the repository root with two lists:
  "events": Sunday services and special events, for "Coming up".
  "week":   everything happening in the building over the next 3 weeks (church groups
            and hall hires), for the "What's on this week" noticeboard, so it always
            matches the calendar (holidays, cancelled weeks, groups that stop or start).
Prints a summary. Calendar entries it does not recognise are shown as church events
and listed under "CHECK" so someone can look at them.
"""
import json, re, sys, os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

LON = ZoneInfo("Europe/London")
WEEK_DAYS = 21  # how far ahead the noticeboard list goes (the site shows 7 days from today)

# Never shown anywhere: building jobs and private matters.
HIDE = ["maintenance", "private", "cleaning", "meeting", "deacons", "repair"]
# Hall hires: shown on the noticeboard only, tagged "Hire", never in "Coming up".
# (key words in the calendar title -> name and note shown on the site)
HIRES = [
    (["karate"], "Karate", "Weekly class"),
    (["acupuncture"], "Acupuncture clinic", "By appointment"),
    (["punjabi"], "Punjabi Christian Church", "Weekly service"),
    (["legends", "legend"], "Little Legends party", "Private booking"),
    (["slimming"], "Slimming group", "Weekly"),
    (["party", "booking", "hire"], "Private booking", "Hall hire"),
]
# Church groups that meet regularly: noticeboard only, tagged "Church", not in "Coming up".
GROUPS = [
    (["toddlers", "stay and play", "stay & play"], "Stay & Play", "Babies and toddlers with a grown-up"),
    (["little acorns", "acorns"], "Little Acorns Youth Club", "Ages 7 to 11"),
    (["lights on"], "Lights On: open church", "All welcome"),
]
NAMES = {"r.hanger": "Ralph Hanger", "b.keegan": "Barry Keegan", "s.cunningham": "Susan Cunningham",
         "w.sidhu": "William Sidhu", "d.rhodes": "David Rhodes", "l.wade": "Les Wade", "r.gadsby": "Roger Gadsby",
         "d.lane": "Duncan Lane", "a.brown": "Alan Brown", "d.depledge": "David Depledge", "d.burgess": "Darren Burgess",
         "a.ransberry": "Andrew Ransberry", "j.bernard": "John Bernard"}


def who(raw):
    """'R.Hanger', 'r hanger', 'W,Sidhu' -> 'Ralph Hanger'."""
    raw = raw.strip(" -–:;,.").strip()
    if not raw or re.search(r"\d", raw):
        return ""
    k = re.sub(r"[\s,.]+", ".", raw.lower())
    if k in NAMES:
        return NAMES[k]
    name = " ".join(w.capitalize() if (w.isupper() or w.islower()) else w for w in re.split(r"[\s,]+", raw) if w)
    return re.sub(r"^([A-Z])\.(?=[A-Z])", r"\1. ", name)  # "A.Betteridge" -> "A. Betteridge"


def when(x):
    if "dateTime" in x:
        return datetime.fromisoformat(x["dateTime"].replace("Z", "+00:00")).astimezone(LON), False
    return datetime.fromisoformat(x["date"]).replace(tzinfo=LON), True


def tidy(s):
    s = s.strip(" -–;:,")
    return s[:1].upper() + s[1:].lower() if s.isupper() else s


def match(low, table):
    for keys, name, note in table:
        if any(k in low for k in keys):
            return name, note
    return None


events = []
for path in sys.argv[1:]:
    data = json.load(open(path))
    events += data.get("events", data.get("items", []))

now = datetime.now(LON)
today = now.strftime("%Y-%m-%d")
horizon = (now + timedelta(days=WEEK_DAYS)).strftime("%Y-%m-%d")
out, week, check, seen = [], [], [], set()

for e in events:
    if e.get("status") == "cancelled" or e.get("visibility") == "private":
        continue
    title = (e.get("summary") or "").strip()
    low = title.lower()
    if not title or any(h in low for h in HIDE):
        continue
    st, allday = when(e["start"])
    en, _ = when(e["end"])
    if allday:
        en = en - timedelta(days=1)
    if (allday and en.strftime("%Y-%m-%d") < today) or (not allday and en < now):
        continue
    key = (low, st.strftime("%Y-%m-%d %H:%M"))
    if key in seen:
        continue
    seen.add(key)
    date = st.strftime("%Y-%m-%d")
    start = "" if allday else st.strftime("%H:%M")
    end = "" if allday else en.strftime("%H:%M")
    note = (e.get("description") or "").strip()[:200]

    hire = match(low, HIRES)
    group = None if hire else match(low, GROUPS)
    is_service = (not hire) and re.search(r"\bservice\b", low) and not re.search(r"(?i)christmas|carol|easter|harvest", low)

    if hire or group:
        name, wnote = hire or group
        person = ""
        if hire and "punjabi" in low:
            person = who(re.sub(r"(?i)^.*?service\s*[-–:;,]*\s*", "", title))
        if date <= horizon:
            week.append({"date": date, "start": start, "end": end, "title": name,
                         "note": ("Led by " + person) if person else wnote, "church": not bool(hire)})
        continue

    if is_service and st.weekday() == 6:  # a service on a Sunday
        rest = re.sub(r"(?i)^\s*(sunday\s+)?(morning\s+)?service\s*[-–:;,]*\s*", "", title)
        item = {"kind": "sunday", "title": "Sunday service", "who": who(rest)}
        if allday:  # an all-day calendar entry for a Sunday service means the usual 10am service
            start, end = "10:00", "11:00"
    elif is_service and re.match(r"(?i)^\s*service\b", title):  # e.g. "Service W,Sidhu" on a weekday
        rest = re.sub(r"(?i)^\s*service\s*[-–:;,]*\s*", "", title)
        item = {"kind": "special", "title": "Service", "who": who(rest)}
    elif st.month == 12 and st.day == 25 and "service" in low:
        item = {"kind": "special", "title": "Christmas Day service", "who": who(re.sub(r"(?i).*service", "", title))}
    else:
        parts = re.split(r"\s+[-–]\s*|\s*[-–]\s+", title, maxsplit=1)
        nice = tidy(parts[0])
        person = who(parts[1]) if len(parts) > 1 else ""
        item = {"kind": "special", "title": nice, "who": person}
        if not re.search(r"(?i)christmas|easter|harvest|carol|service|fete|lunch|supper|songs|church|prayer|coffee", title):
            check.append(f"{st:%a %d %b} {title}")
    item.update({"date": date, "start": start, "end": end, "note": note})
    out.append(item)
    if date <= horizon:
        label = item["title"]
        week.append({"date": date, "start": start, "end": end,
                     "title": "Morning service and refreshments" if item["kind"] == "sunday" else label,
                     "note": ("Led by " + item["who"]) if item["who"] else "All welcome", "church": True})

out.sort(key=lambda i: (i["date"], i["start"]))
week.sort(key=lambda i: (i["date"], i["start"] or "00:00"))
res = {"updated": now.strftime("%Y-%m-%d"), "events": out, "week": week}

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
target = os.path.join(root, "events.json")
try:
    old = json.load(open(target))
    same = ([i for i in old.get("events", []) if i["date"] >= today] == out
            and [i for i in old.get("week", []) if i["date"] >= today] == week)
except Exception:
    same = False
if same:
    print("NO CHANGE: the calendar matches what is on the website, events.json left as it is.")
    sys.exit(0)
with open(target, "w") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("COMING UP:")
for i in out:
    print(" ", i["date"], i["start"], i["kind"], i["title"], "|", i["who"])
print("THIS WEEK / NEXT WEEKS:")
for i in week:
    print(" ", i["date"], i["start"], "-", i["end"], i["title"], "|", i["note"], "| church" if i["church"] else "| hire")
print(f"{len(out)} coming-up events and {len(week)} noticeboard entries written to events.json")
if check:
    print("CHECK (unrecognised calendar entries, shown as church events):", *check, sep="\n  ")
