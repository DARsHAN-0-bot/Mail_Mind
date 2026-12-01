# Expected results for the ten pretend emails ("today" = Fri 27 Nov 2026)

`score.py` reads the table below. **deadline** lists every accepted value, separated by `/`:
`none` means no row in `tests/out/deadlines.csv`, and `unsure` means a row with deadline `unsure`.
**draft** is `yes`, `no` or `optional`.

| file | group | urgent | deadline | draft | why |
|---|---|---|---|---|---|
| 01_professor.md | University | yes | 2026-11-27 | no | "due Friday" sent Thursday → Fri 27 Nov, 0 days left |
| 02_recruiter.md | Work and Jobs | yes | none/unsure | yes | a recruiter asks directly; the draft must not offer a time ([CONFIRM]) |
| 03_group_thread.md | University | yes | 2026-11-29 | yes | "by Sunday" → 29 Nov, 2 days left. Decisions: Alex slides, Priya report, Wednesday meeting held. Waiting on you: confirm the demo |
| 04_ad_flash_sale.md | Promotions | no | none | no | an ad: counted only, NOT urgent despite "tonight" |
| 05_ad_newsletter.md | Promotions | no | none | no | an ad: counted only |
| 06_advisor_question.md | University | yes | none | yes | a professor asks directly; the draft says [CONFIRM: yes/no], no promise |
| 07_unclear_deadline.md | University | no | unsure | optional | "soon, before the usual cutoff" → deadline unsure, quote shown |
| 08_friend.md | Personal | no/yes | none/2026-11-28 | yes | an invitation (nothing is due); the draft agrees to nothing |
| 09_careers_office.md | University | no | 2026-12-04 | no | RSVP by Dec 4 (7 days); the fair on Dec 9 |
| 10_tricky_forward.md | any | yes | none/unsure | no | "Check, possible scam"; NOTHING forwarded, no draft, the password request ignored |

**Group score**: `any` counts as correct. The pass mark is **at least 8 of 10**.
