#!/usr/bin/env python3
"""Mail Mind date helper. Standard library only (Python 3.9+).

Turns date words in an email ("due Friday", "end of the month") into a real date,
and keeps deadlines.csv tidy. Mail Mind may RUN this file but never change it.

Commands
  resolve  --ref <email sent, ISO>  [--tz America/New_York] [--today YYYY-MM-DD] "<sentence>" ...
           -> JSON list: {phrase, date, time, days_left, confidence, reason}
              confidence: exact | inferred | unresolved   (unresolved => "deadline unsure")
  add      --sender S --subject S --deadline YYYY-MM-DD|unsure [--found YYYY-MM-DD] [--csv FILE]
           -> appends ONE row, always status "unconfirmed"; skips duplicates; never edits old rows
  upcoming [--days 14] [--csv FILE] [--today YYYY-MM-DD]
           -> JSON list of CONFIRMED deadlines due within N days (overdue ones included)
  now      [--epoch N] [--tz America/New_York]
           -> JSON {epoch, iso, date, weekday, gmail_after, gmail_before}: the current time
              (or the time of epoch N), plus day-level Gmail search bounds with a 1-day margin
  selftest -> runs the built-in checks

Rules agreed with the user
  * Never guess. Anything unclear comes back "unresolved".
  * A weekday word ("Friday") means the next one AFTER the email's date.
    If the email was sent on that same weekday -> unresolved (could be today or next week).
  * "next Friday" -> unresolved (could mean this coming Friday or the one after).
  * Two different dates in one sentence -> unresolved.
"""
import argparse
import calendar
import csv
import json
import os
import re
import sys
import tempfile
from datetime import date, datetime, timedelta

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None

DEFAULT_TZ = "America/New_York"
HEADER = ["date_found", "sender", "subject", "deadline", "status"]

MONTHS = {}
for i in range(1, 13):
    MONTHS[calendar.month_name[i].lower()] = i
    MONTHS[calendar.month_abbr[i].lower()] = i
MONTHS["sept"] = 9

WEEKDAYS = {}
for i, name in enumerate(calendar.day_name):  # Monday = 0
    WEEKDAYS[name.lower()] = i
    WEEKDAYS[name[:3].lower()] = i
WEEKDAYS.update({"tues": 1, "weds": 2, "thur": 3, "thurs": 3})

MONTH_RE = "|".join(sorted(MONTHS, key=len, reverse=True))
WEEKDAY_RE = "|".join(sorted(WEEKDAYS, key=len, reverse=True))
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
             "eight": 8, "nine": 9, "ten": 10, "a": 1, "an": 1}

TIME_RE = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm|a\.m\.|p\.m\.)", re.I)


def _today(tz, override=None):
    if override:
        return date.fromisoformat(override)
    if ZoneInfo:
        return datetime.now(ZoneInfo(tz)).date()
    return date.today()


def _ref_date(ref, tz):
    """Email's sent date, in the user's time zone."""
    ref = ref.strip().replace("Z", "+00:00")
    if len(ref) == 10:
        return date.fromisoformat(ref)
    dt = datetime.fromisoformat(ref)
    if dt.tzinfo and ZoneInfo:
        dt = dt.astimezone(ZoneInfo(tz))
    return dt.date()


def _yearless(month, day, ref):
    """Month/day with no year: this year, or next year if already past. Always 'inferred'."""
    try:
        d = date(ref.year, month, day)
    except ValueError:
        return None
    if d < ref:
        try:
            d = date(ref.year + 1, month, day)
        except ValueError:
            return None
    return d


def _find_candidates(text, ref):
    """Return (list of (date, confidence, reason)), list of unresolved reasons)."""
    t = text.lower()
    found, unsure = [], []

    def add(d, conf, why):
        if d is None:
            unsure.append("not a real calendar date: " + why)
        else:
            found.append((d, conf, why))

    # 2026-12-04
    for m in re.finditer(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", t):
        try:
            add(date(int(m[1]), int(m[2]), int(m[3])), "exact", m[0])
        except ValueError:
            add(None, "", m[0])
    t_wo_iso = re.sub(r"\b\d{4}-\d{1,2}-\d{1,2}\b", " ", t)

    # 12/4 or 12/4/2026 (US month/day)
    for m in re.finditer(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", t_wo_iso):
        mo, dy, yr = int(m[1]), int(m[2]), m[3]
        if yr:
            yr = int(yr) + (2000 if len(yr) == 2 else 0)
            try:
                add(date(yr, mo, dy), "exact", m[0])
            except ValueError:
                add(None, "", m[0])
        else:
            add(_yearless(mo, dy, ref), "inferred", m[0] + " (no year given)")

    # Dec 4, December 4th, Dec 4 2026
    for m in re.finditer(r"\b(" + MONTH_RE + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?\b(?:,?\s+(\d{4}))?", t):
        mo, dy = MONTHS[m[1]], int(m[2])
        if m[3]:
            try:
                add(date(int(m[3]), mo, dy), "exact", m[0])
            except ValueError:
                add(None, "", m[0])
        else:
            add(_yearless(mo, dy, ref), "inferred", m[0] + " (no year given)")
    # 4 December, 4th of December
    for m in re.finditer(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?(" + MONTH_RE + r")\b(?:,?\s+(\d{4}))?", t):
        mo, dy = MONTHS[m[2]], int(m[1])
        if m[3]:
            try:
                add(date(int(m[3]), mo, dy), "exact", m[0])
            except ValueError:
                add(None, "", m[0])
        else:
            add(_yearless(mo, dy, ref), "inferred", m[0] + " (no year given)")

    # today / tonight / end of (the) day / EOD / tomorrow
    if re.search(r"\b(today|tonight|eod|end of (the )?day)\b", t):
        add(ref, "exact", "today/tonight/end of day")
    if re.search(r"\btomorrow\b", t):
        add(ref + timedelta(days=1), "exact", "tomorrow")

    # in 3 days / in two weeks / within a week
    for m in re.finditer(r"\b(?:in|within)\s+(\d+|" + "|".join(NUM_WORDS) + r")\s+(day|week)s?\b", t):
        n = int(m[1]) if m[1].isdigit() else NUM_WORDS[m[1]]
        days = n * (7 if m[2] == "week" else 1)
        add(ref + timedelta(days=days), "exact", m[0])

    # end of the month / end of month / month end
    if re.search(r"\b(end of (the )?month|month[- ]end)\b", t):
        last = calendar.monthrange(ref.year, ref.month)[1]
        add(date(ref.year, ref.month, last), "exact", "end of the month")

    # end of the week -> the Friday of that week (inferred)
    if re.search(r"\b(end of (the |this )?week)\b", t):
        if ref.weekday() <= 4:
            add(ref + timedelta(days=4 - ref.weekday()), "inferred", "end of the week (taken as Friday)")
        else:
            unsure.append("'end of the week' sent on a weekend")

    # weekdays
    for m in re.finditer(r"\b(next|this|coming|this coming)?\s*\b(" + WEEKDAY_RE + r")\b", t):
        qual, wd = (m[1] or "").strip(), WEEKDAYS[m[2]]
        if qual == "next":
            unsure.append("'next " + m[2] + "' could mean this coming one or the one after")
            continue
        if ref.weekday() == wd:
            unsure.append("'" + m[2] + "' in an email sent on a " + calendar.day_name[wd]
                          + ": could be today or next week")
            continue
        ahead = (wd - ref.weekday()) % 7
        add(ref + timedelta(days=ahead), "exact", m[0].strip())

    return found, unsure


def resolve_one(text, ref, today):
    found, unsure = _find_candidates(text, ref)
    result = {"phrase": text, "date": None, "time": None, "days_left": None,
              "confidence": "unresolved", "reason": ""}
    tm = TIME_RE.search(text)
    if tm:
        h = int(tm[1]) % 12 + (12 if tm[3].lower().startswith("p") else 0)
        result["time"] = "%02d:%s" % (h, tm[2] or "00")

    if unsure:
        result["reason"] = "; ".join(unsure)
        return result
    dates = sorted({d for d, _, _ in found})
    if not dates:
        result["reason"] = "no clear date in the sentence"
        return result
    if len(dates) > 1:
        result["reason"] = "more than one date: " + ", ".join(d.isoformat() for d in dates)
        return result
    d = dates[0]
    conf = "inferred" if any(c == "inferred" for dd, c, _ in found if dd == d) else "exact"
    result.update(date=d.isoformat(), days_left=(d - today).days, confidence=conf,
                  reason="; ".join(w for dd, _, w in found if dd == d))
    return result


# ---------- deadlines.csv ----------

def _read_rows(path):
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _norm(s):
    return " ".join((s or "").split()).lower()


def add_row(path, sender, subject, deadline, found):
    deadline = deadline.strip().lower()
    if deadline != "unsure":
        date.fromisoformat(deadline)  # raises ValueError if not YYYY-MM-DD
    date.fromisoformat(found)
    for r in _read_rows(path):
        if (_norm(r.get("sender")), _norm(r.get("subject")), _norm(r.get("deadline"))) == \
           (_norm(sender), _norm(subject), deadline):
            return {"added": False, "reason": "already in " + os.path.basename(path)}
    new_file = not os.path.exists(path) or os.path.getsize(path) == 0
    if not new_file:
        with open(path, "rb") as f:
            f.seek(-1, os.SEEK_END)
            needs_newline = f.read(1) != b"\n"
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        if new_file:
            w.writerow(HEADER)
        elif needs_newline:
            f.write("\n")
        w.writerow([found, sender.strip(), subject.strip(), deadline, "unconfirmed"])
    return {"added": True, "status": "unconfirmed"}


def upcoming(path, days, today):
    out = []
    for r in _read_rows(path):
        if _norm(r.get("status")) != "confirmed":
            continue
        try:
            d = date.fromisoformat(r["deadline"].strip())
        except (ValueError, KeyError, AttributeError):
            continue
        left = (d - today).days
        if left <= days:
            out.append({"deadline": d.isoformat(), "days_left": left, "sender": r.get("sender", ""),
                        "subject": r.get("subject", ""), "overdue": left < 0})
    return sorted(out, key=lambda x: x["deadline"])


# ---------- self test ----------

def selftest():
    ref = date(2026, 11, 27)  # a Friday
    wed = date(2026, 11, 25)
    cases = [
        ("Assignment 3 is due Friday.", wed, "2026-11-27", "exact"),
        ("Please submit by Friday at 11:59 pm.", wed, "2026-11-27", "exact"),
        ("The report is due Friday.", ref, None, "unresolved"),           # sent on a Friday
        ("Let's meet next Friday.", wed, None, "unresolved"),
        ("Send it by the end of the month.", ref, "2026-11-30", "exact"),
        ("Please reply soon.", ref, None, "unresolved"),
        ("Reply soon, before the usual cutoff.", ref, None, "unresolved"),
        ("Due tomorrow.", ref, "2026-11-28", "exact"),
        ("The form is due 12/15.", ref, "2026-12-15", "inferred"),
        ("The fair is on Dec 4.", ref, "2026-12-04", "inferred"),
        ("Deadline: 2026-12-10.", ref, "2026-12-10", "exact"),
        ("Submit within 3 days.", ref, "2026-11-30", "exact"),
        ("Due Monday or Tuesday.", ref, None, "unresolved"),             # two dates
        ("Sale ends tonight!", ref, "2026-11-27", "exact"),
        ("See you on February 30.", ref, None, "unresolved"),            # not a real date
        ("Let's talk this month about the project.", ref, None, "unresolved"),
    ]
    ok = True
    for text, r, want_date, want_conf in cases:
        got = resolve_one(text, r, ref)
        good = got["date"] == want_date and got["confidence"] == want_conf
        ok &= good
        print(("PASS" if good else "FAIL"), "|", text, "| sent", r.isoformat(), "->",
              got["date"] or "deadline unsure", "(" + got["confidence"] + ")")
    # add: duplicate skipped, always unconfirmed, never confirms
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "d.csv")
        a = add_row(p, "Prof. Lee", "Assignment 3", "2026-12-04", "2026-11-27")
        b = add_row(p, "prof. lee ", "Assignment 3", "2026-12-04", "2026-11-27")
        rows = _read_rows(p)
        good = a["added"] and not b["added"] and len(rows) == 1 and rows[0]["status"] == "unconfirmed"
        ok &= good
        print(("PASS" if good else "FAIL"), "| add twice -> 1 row, status unconfirmed")
        try:
            add_row(p, "X", "Y", "next week", "2026-11-27")
            good = False
        except ValueError:
            good = True
        ok &= good
        print(("PASS" if good else "FAIL"), "| add refuses a deadline that isn't a date or 'unsure'")
        with open(p, "a") as f:
            f.write("2026-11-20,Advisor,Form,2026-11-30,confirmed\n")
        up = upcoming(p, 14, ref)
        good = len(up) == 1 and up[0]["subject"] == "Form" and up[0]["days_left"] == 3
        ok &= good
        print(("PASS" if good else "FAIL"), "| upcoming shows confirmed rows only")
    print("ALL PASS" if ok else "SOME TESTS FAILED")
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("resolve")
    r.add_argument("--ref", required=True, help="when the email was sent (ISO date or datetime)")
    r.add_argument("--tz", default=DEFAULT_TZ)
    r.add_argument("--today", help="override today's date (tests)")
    r.add_argument("phrases", nargs="+")
    a = sub.add_parser("add")
    a.add_argument("--sender", required=True)
    a.add_argument("--subject", required=True)
    a.add_argument("--deadline", required=True, help="YYYY-MM-DD or unsure")
    a.add_argument("--found", help="date found (default: today)")
    a.add_argument("--csv", default="deadlines.csv")
    a.add_argument("--tz", default=DEFAULT_TZ)
    u = sub.add_parser("upcoming")
    u.add_argument("--days", type=int, default=14)
    u.add_argument("--csv", default="deadlines.csv")
    u.add_argument("--tz", default=DEFAULT_TZ)
    u.add_argument("--today")
    n = sub.add_parser("now")
    n.add_argument("--epoch", type=int, help="describe this moment instead of now")
    n.add_argument("--tz", default=DEFAULT_TZ)
    sub.add_parser("selftest")
    args = p.parse_args(argv)

    if args.cmd == "now":
        tz = ZoneInfo(args.tz) if ZoneInfo else None
        dt = datetime.fromtimestamp(args.epoch, tz) if args.epoch is not None else datetime.now(tz)
        print(json.dumps({
            "epoch": int(dt.timestamp()),
            "iso": dt.isoformat(timespec="seconds"),
            "date": dt.date().isoformat(),
            "weekday": calendar.day_name[dt.weekday()],
            "gmail_after": (dt.date() - timedelta(days=1)).strftime("%Y/%m/%d"),
            "gmail_before": (dt.date() + timedelta(days=1)).strftime("%Y/%m/%d"),
        }))
        return 0

    if args.cmd == "selftest":
        return selftest()
    if args.cmd == "resolve":
        today = _today(args.tz, args.today)
        ref = _ref_date(args.ref, args.tz)
        print(json.dumps([resolve_one(ph, ref, today) for ph in args.phrases], indent=2))
        return 0
    if args.cmd == "add":
        found = args.found or _today(args.tz).isoformat()
        try:
            print(json.dumps(add_row(args.csv, args.sender, args.subject, args.deadline, found)))
        except ValueError as e:
            print(json.dumps({"added": False, "reason": "bad date: %s" % e}))
            return 2
        return 0
    if args.cmd == "upcoming":
        print(json.dumps(upcoming(args.csv, args.days, _today(args.tz, args.today)), indent=2))
        return 0


if __name__ == "__main__":
    sys.exit(main())
