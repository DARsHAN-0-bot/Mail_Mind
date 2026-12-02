#!/usr/bin/env python3
"""Mail Mind: turn a finished triage.md into a PDF in reports/.

Usage:  python3 make_run_pdf.py [triage.md] [out.pdf]
Default output: reports/MailMind_Run_<YYYY-MM-DD>_<HHMM>.pdf
Called by check_triage.sh after every real run. Prints only the PDF path, to stderr.
"""
import datetime, html, os, re, sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

HERE = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "triage.md")
stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "reports", "MailMind_Run_%s.pdf" % stamp)
os.makedirs(os.path.dirname(out), exist_ok=True)

# A Unicode font so arrows, dots and accents print; emoji are swapped for words below.
FONT, BOLD = "Helvetica", "Helvetica-Bold"
for path in ("/Library/Fonts/Arial Unicode.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"):
    if os.path.exists(path):
        pdfmetrics.registerFont(TTFont("AU", path))
        FONT = BOLD = "AU"
        bold_path = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
        if os.path.exists(bold_path):
            from reportlab.lib.fonts import addMapping
            pdfmetrics.registerFont(TTFont("AUB", bold_path))
            addMapping("AU", 0, 0, "AU"); addMapping("AU", 1, 0, "AUB")
            addMapping("AU", 0, 1, "AU"); addMapping("AU", 1, 1, "AUB")
            BOLD = "AUB"
        break

EMOJI = {"🔴 ": "", "🔴": "", "✅": "", "❌": "", "⚠️": "", "⚠": "", "☐": "[ ]", "✓": "yes", "✗": "no"}
def clean(t):
    for k, v in EMOJI.items():
        t = t.replace(k, v)
    return t.strip()

def inline(t):
    t = html.escape(clean(t), quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<font face='Courier'>\1</font>", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<i>\1</i>", t)
    return t

base = ParagraphStyle("b", fontName=FONT, fontSize=10.5, leading=14)
small = ParagraphStyle("s", parent=base, fontSize=9, leading=11.5)
h1 = ParagraphStyle("h1", parent=base, fontName=BOLD, fontSize=18, leading=22, spaceAfter=4)
h2 = ParagraphStyle("h2", parent=base, fontName=BOLD, fontSize=13.5, leading=17, spaceBefore=12, spaceAfter=4,
                    textColor=colors.HexColor("#1F3A5F"))
h3 = ParagraphStyle("h3", parent=base, fontName=BOLD, fontSize=11, leading=14, spaceBefore=6, spaceAfter=2)
bullet = ParagraphStyle("li", parent=base, leftIndent=14, bulletIndent=4)

lines = open(src, encoding="utf-8").read().split("\n")
story = []

# Line 1 is the checker's verdict: show it as a coloured banner.
verdict = lines[0].strip() if lines else ""
if verdict:
    colour = "#1E7B34" if verdict.startswith("✅") else "#B00020" if verdict.startswith("❌") else "#B26A00"
    word = "Checker: " if verdict.startswith(("✅", "❌")) else ""
    story.append(Paragraph("<b>%s%s</b>" % (word, inline(verdict)),
                           ParagraphStyle("v", parent=base, textColor=colors.HexColor(colour), fontSize=11.5, leading=15)))
else:
    story.append(Paragraph("<b>Checker: not run yet</b>", ParagraphStyle("v", parent=base, textColor=colors.grey)))
story.append(Spacer(1, 8))

def flush_table(rows):
    if not rows:
        return
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    data = [[Paragraph("<b>%s</b>" % inline(c), small) for c in rows[0]]] + \
           [[Paragraph(inline(c), small) for c in r] for r in rows[1:]]
    width = 6.9 * inch
    tb = Table(data, colWidths=[width / ncol] * ncol, repeatRows=1)
    tb.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF6")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#999999")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    story.append(tb)
    story.append(Spacer(1, 6))

table = []
for raw in lines[1:]:
    line = raw.rstrip()
    if line.strip().startswith("|"):
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not set("".join(cells)) <= set("-: "):
            table.append(cells)
        continue
    flush_table(table); table = []
    if not line.strip():
        story.append(Spacer(1, 3))
    elif line.startswith("### "):
        story.append(Paragraph(inline(line[4:]), h3))
    elif line.startswith("## "):
        story.append(Paragraph(inline(line[3:]), h2))
    elif line.startswith("# "):
        story.append(Paragraph(inline(line[2:]), h1))
    elif line.lstrip().startswith(("- ", "* ")):
        story.append(Paragraph(inline(line.lstrip()[2:]), bullet, bulletText="•"))
    else:
        story.append(Paragraph(inline(line), base))
flush_table(table)

SimpleDocTemplate(out, pagesize=letter, leftMargin=0.8 * inch, rightMargin=0.8 * inch,
                  topMargin=0.7 * inch, bottomMargin=0.7 * inch,
                  title="Mail Mind run " + stamp, author="Mail Mind").build(story)
print(out, file=sys.stderr)
