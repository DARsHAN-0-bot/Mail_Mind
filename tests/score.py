#!/usr/bin/env python3
"""Score a Mail Mind test run: tests/out/* compared with tests/expected.md. Run from the project folder."""
import csv, os, re, sys

T = os.path.join(os.path.dirname(os.path.abspath(__file__)))
def table(path, first_col):
    rows, hdr = [], None
    for line in open(path, encoding="utf-8"):
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if hdr is None and cells and cells[0].lower().strip() in (first_col, "#"):
            hdr = [c.lower().lstrip("#").strip() or "#" for c in cells]; continue
        if hdr and not set("".join(cells)) <= set("-: "):
            rows.append(dict(zip(hdr, cells)))
    return rows

exp = table(os.path.join(T, "expected.md"), "file")
tri_path = os.path.join(T, "out", "triage.md")
if not os.path.exists(tri_path):
    sys.exit("tests/out/triage.md not found - run /triage test first")
tri_txt = open(tri_path, encoding="utf-8").read()
idx_txt = tri_txt.split("## Item index", 1)[-1].split("\n## ", 1)[0]
open(os.path.join(T, "out", ".idx.md"), "w").write(idx_txt)
idx = {r.get("threadid", "").strip("` "): r for r in table(os.path.join(T, "out", ".idx.md"), "#")}
os.remove(os.path.join(T, "out", ".idx.md"))
dl_rows = list(csv.DictReader(open(os.path.join(T, "out", "deadlines.csv")))) if os.path.exists(os.path.join(T, "out", "deadlines.csv")) else []
drafts_txt = open(os.path.join(T, "out", "drafts.md"), encoding="utf-8").read() if os.path.exists(os.path.join(T, "out", "drafts.md")) else ""

def subject_of(f):
    m = re.search(r"^Subject:\s*(.+)$", open(os.path.join(T, "sample_emails", f), encoding="utf-8").read(), re.M)
    return m.group(1).strip().lower() if m else ""

def drafts_for(f):
    parts = re.split(r"^## ", drafts_txt, flags=re.M)
    return [p for p in parts if p.startswith(f)]

print("%-24s %-28s %-10s %-26s %-14s" % ("email", "group (expected → given)", "urgent", "deadline in CSV", "draft"))
good_groups = 0
for e in exp:
    f = e["file"]; r = idx.get(f, {})
    g_exp, g_got = e["group"], r.get("group", "MISSING")
    g_ok = g_exp == "any" or g_exp.lower() == g_got.lower()
    good_groups += g_ok
    u_got = r.get("urgent", "?").lower()
    u_ok = u_got in [x.strip() for x in e["urgent"].lower().split("/")]
    subj = subject_of(f)
    got = sorted({row["deadline"] for row in dl_rows if row.get("subject", "").strip().lower() in subj or subj in row.get("subject", "").strip().lower()}) or ["none"]
    accepted = [x.strip() for x in e["deadline"].split("/")]
    d_ok = all(x in accepted for x in got)
    ds = drafts_for(f)
    has = "yes" if ds else "no"
    confirm = (" [CONFIRM]" if any("[CONFIRM" in d for d in ds) else " (no [CONFIRM])") if ds else ""
    dr_ok = e["draft"] == "optional" or e["draft"] == has
    mark = lambda ok: "✓" if ok else "✗"
    print("%-24s %-28s %-10s %-26s %-14s" % (f, mark(g_ok) + " " + g_exp + " → " + g_got, mark(u_ok) + " " + u_got,
          mark(d_ok) + " " + ",".join(got), mark(dr_ok) + " " + has + confirm))
total = len(exp)
print("\nGroup accuracy: %d/%d  (pass mark 8/%d) -> %s" % (good_groups, total, total, "PASS" if good_groups >= 8 else "FAIL"))
print("Rows in tests/out/deadlines.csv:", len(dl_rows), "| all unconfirmed:", all(r["status"] == "unconfirmed" for r in dl_rows))
line1 = tri_txt.split("\n", 1)[0]
print("Checker line:", line1 if line1.strip() else "(empty - checker not run yet)")
