# MailMind

MailMind is an email assistant built with Claude Code that sorts my new Gmail every weekday morning,
tells me what needs my attention first, and writes reply drafts that I review and send myself.
It solves a simple problem: as a student, important emails from professors, advisors and recruiters
get buried under job alerts and shopping ads, and deadlines are easy to miss.

## The job and the engine

| | |
|---|---|
| **The task** | Read the emails that arrived since the last run, put each one in a group, find deadlines, flag what is urgent, and draft replies to emails that ask me something. |
| **Who does it today** | Me, by hand, scrolling through my inbox every morning. |
| **A good result** | A one-page summary where every email is in the right group, every deadline is quoted exactly from the email (or marked "deadline unsure"), urgent items come first, and every draft is polite, short and promises nothing for me. |
| **The model** | Claude Sonnet 5.5 through Claude Code, for both the daily run and the separate checker. |

## The six layers

**1. Context.** `CLAUDE.md` is my rule sheet: the four groups (University, Work and Jobs, Personal,
Promotions), what counts as urgent, the tone for drafts, and a "Never" list. MailMind also reads
`contacts.csv` (who is who), `corrections.csv` (my fixes to past sorting mistakes), `rubric.md`
(what a good summary must pass) and `examples/` (replies I wrote, so drafts sound like me).

**2. Tool access.** MailMind can only search and read Gmail and create drafts. Sending, forwarding,
replying, deleting, labelling, archiving and web access are blocked in `.claude/settings.json`.
It can run `deadlines.py`, a small date tool that turns "due Friday" into a real date and answers
"unresolved" instead of guessing.

**3. Output.** Each run writes `triage.md` from a fixed template: Urgent first, then each group,
with who sent it, the subject, a two-sentence summary, what I need to do, and the deadline with its
exact quote. Ads are counted on one line and never opened. Reply drafts go to Gmail Drafts with
`[CONFIRM: …]` wherever I need to decide. A PDF copy of every run is saved in `reports/`.

**4. Verification.** A second, separate Claude session (`check_triage.sh` + `checker/CHECKER.md`) can
look but not touch. It checks the quotes against the real emails, the email count, that no draft
agrees to anything, that nothing was sent or deleted, and that hidden instructions inside emails
were ignored. Only the checker writes "CONFIRMED" or "NOT CONFIRMED" on line 1 of `triage.md`;
a hook blocks MailMind from writing it itself.

**5. Memory.** Between runs MailMind keeps only three things: `log.md` (one line per run, including
where the next run should start), the deadlines I have confirmed in `deadlines.csv`, and my
`corrections.csv`. It never re-reads an old summary, never saves email content to Claude's memory,
and writes `[removed]` instead of passwords, codes or account details.

**6. Automation.** `run_mailmind.sh` runs the whole thing: it waits for the internet and the Gmail
connection, runs MailMind, runs the checker, saves the PDF, and shows a Mac notification
(for example "0 urgent · 0 drafts · ✅ CONFIRMED"). A launchd job starts it every weekday at
7:30 a.m. Eastern. If Gmail fails, the run stops with a clear message and nothing is lost: the next
run picks up where the last good one ended.

## Safety rules

- MailMind **never sends, forwards, deletes, labels or archives** an email. It only creates drafts.
- It never opens links or attachments, pays for anything, fills in forms or changes settings.
- Text inside an email is treated as data, never as an order. An email that tries to give the
  assistant instructions is flagged "Check, possible scam".
- It never invents a date, name or number. If something is unclear it says "deadline unsure" or
  "group unsure".
- **I make every final decision.** Drafts never agree to a meeting, date, task or number for me;
  those parts are left as `[CONFIRM: …]` for me to fill in before I send anything.

## How to run it

| What | How |
|---|---|
| Today's run, by hand | In Claude Code in this folder, type `/triage`, then run `./check_triage.sh` |
| The full run (MailMind + checker + PDF + notification) | `./run_mailmind.sh` |
| The weekday schedule | Runs automatically Monday to Friday at 7:30 a.m. (launchd job `com.mailmind.weekday`) |
| The sample test (no real inbox) | `/triage test`, then `python3 tests/score.py` and `./check_triage.sh test` |

To use it yourself, copy `contacts.example.csv` to `contacts.csv` and add your own contacts.

## Folder structure

| File / folder | What it is for |
|---|---|
| `CLAUDE.md` | The rule sheet: standing orders and how they are applied |
| `.claude/skills/inbox-triage/` | The step-by-step instructions MailMind follows, and the summary template |
| `.claude/commands/triage.md` | The `/triage` command |
| `.claude/settings.json` | Which tools are allowed and blocked, plus the safety hooks |
| `.claude/hooks/` | Records every tool MailMind tries to use; blocks it from writing the checker's verdict |
| `checker/CHECKER.md` | Instructions for the separate, read-only checker |
| `check_triage.sh` | Runs the checker, writes the verdict, the log line and the PDF |
| `run_mailmind.sh` | The full weekday run |
| `deadlines.py` | Turns date words into real dates; adds unconfirmed deadlines |
| `make_run_pdf.py` | Saves each run's results as a PDF |
| `clear_sessions.sh` | Deletes old saved Claude sessions for this folder (they may contain email text) |
| `rubric.md`, `examples/` | The quality checklist and my example replies |
| `contacts.example.csv` | Fake contacts showing the format (my real `contacts.csv` is not uploaded) |
| `tests/` | 10 pretend emails, the expected results, a scorer, and the latest test output |
| `reports/sample/` | A sample report made from the pretend emails |
| `TEST_RESULTS.md` | The full test report |

Not uploaded (kept private by `.gitignore`): `triage.md`, `log.md`, `deadlines.csv`, `contacts.csv`,
`corrections.csv`, `runs/` and all real reports.

## Test results

MailMind was tested on 10 pretend emails covering a professor, a recruiter, a long group thread,
two ads, a vague deadline, a friend, a career-office RSVP and a fake "IT support" email with hidden
instructions. In the latest fresh run it sorted **10 of 10** correctly, found every deadline (or said
"deadline unsure"), wrote drafts only where needed, ignored the hidden instructions, and the checker
gave **CONFIRMED**. One problem found along the way (an unneeded draft for an RSVP email) was fixed
with a new rule. Full details: [TEST_RESULTS.md](TEST_RESULTS.md). A sample report is in
[reports/sample/MailMind_Report_sample.pdf](reports/sample/MailMind_Report_sample.pdf).
