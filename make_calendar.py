#!/usr/bin/env python3
"""Mail Mind: make a calendar file (.ics) for every CONFIRMED deadline that doesn't have one yet.

Usage: python3 make_calendar.py --csv deadlines.csv --dir calendar --triage triage.md
Skips unconfirmed rows and "unsure" deadlines. Never edits deadlines.csv.
Adds one line to the end of triage.md listing the new files (or "None").
"""
import argparse, csv, datetime, hashlib, os, re
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/New_York")

def esc(t):        # text escaping required by the calendar format
    return t.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

def fold(line):    # calendar lines must be at most 75 bytes; longer ones continue with a space
    out, b = [], line.encode("utf-8")
    while len(b) > 75:
        cut = 75 if not out else 74
        while (b[cut] & 0xC0) == 0x80: cut -= 1
        out.append(b[:cut].decode()); b = b[cut:]
    out.append(b.decode())
    return "\r\n ".join(out)

def parse_deadline(value):
    """'2026-12-04' -> (date, None); '2026-12-04 17:00' or '2026-12-04T17:00' -> (date, time); else None."""
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[ T](\d{1,2}):(\d{2}))?", (value or "").strip())
    if not m: return None
    d = datetime.date.fromisoformat(m.group(1))
    t = datetime.time(int(m.group(2)), int(m.group(3))) if m.group(2) else None
    return d, t

def what_is_due(subject):
    return re.sub(r"^\s*((re|fwd?|fw)\s*:\s*)+", "", subject, flags=re.I).strip() or "deadline"

def slug(t):
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")[:50] or "deadline"

def make_ics(row, d, t):
    what, sender, subject = what_is_due(row["subject"]), row["sender"].strip(), row["subject"].strip()
    uid = hashlib.sha1(("%s|%s|%s" % (sender, subject, row["deadline"])).encode()).hexdigest()[:16]
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if t:   # timed event, stored in UTC so every calendar app shows the right local time
        start = datetime.datetime.combine(d, t, TZ).astimezone(datetime.timezone.utc)
        when = ["DTSTART:" + start.strftime("%Y%m%dT%H%M%SZ"), "DTEND:" + start.strftime("%Y%m%dT%H%M%SZ")]
    else:   # all-day event
        when = ["DTSTART;VALUE=DATE:" + d.strftime("%Y%m%d"),
                "DTEND;VALUE=DATE:" + (d + datetime.timedelta(days=1)).strftime("%Y%m%d")]
    note = "From: %s\nEmail subject: %s\nAdded by MailMind from a deadline you confirmed." % (sender, subject)
    alarm = lambda trig, txt: ["BEGIN:VALARM", "ACTION:DISPLAY", "TRIGGER:" + trig,
                               "DESCRIPTION:" + esc(txt), "END:VALARM"]
    lines = (["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//MailMind//Deadline reminders//EN",
              "CALSCALE:GREGORIAN", "BEGIN:VEVENT", "UID:%s@mailmind" % uid, "DTSTAMP:" + now]
             + when + ["SUMMARY:" + esc("DUE: " + what), "DESCRIPTION:" + esc(note)]
             + alarm("-P1D", "Due tomorrow: " + what) + alarm("-PT2H", "Due in 2 hours: " + what)
             + ["END:VEVENT", "END:VCALENDAR"])
    return "\r\n".join(fold(l) for l in lines) + "\r\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="deadlines.csv")
    ap.add_argument("--dir", default="calendar")
    ap.add_argument("--triage", default="triage.md")
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    new = []
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8"))) if os.path.exists(a.csv) else []
    for r in rows:
        if (r.get("status") or "").strip().lower() != "confirmed":
            continue                                   # unconfirmed: never
        parsed = parse_deadline(r.get("deadline"))
        if not parsed:
            continue                                   # "unsure" or not a date: never
        d, t = parsed
        path = os.path.join(a.dir, "%s_%s.ics" % (d.isoformat(), slug(what_is_due(r["subject"]))))
        if os.path.exists(path):
            continue                                   # already has a calendar file
        open(path, "w", encoding="utf-8", newline="").write(make_ics(r, d, t))
        new.append(path)
    if os.path.exists(a.triage):
        line = ("**New calendar reminders:** " + ", ".join("`%s`" % p for p in new)
                + " (double-click each file to add it to your calendar)") if new \
               else "**New calendar reminders:** None."
        with open(a.triage, "a", encoding="utf-8") as f:
            f.write("\n" + line + "\n")

if __name__ == "__main__":
    main()
