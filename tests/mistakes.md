# Mistakes log

| Date | Sample | What Mail Mind did | What was expected | What I changed |
|---|---|---|---|---|
| 2026-11-27 | 02_recruiter.md | Draft said "I'd be glad to set up a quick call." | No agreement to the call without [CONFIRM] | SKILL.md step 6: no statements of willingness or intent ("glad to", "happy to", "I will", "I can") outside [CONFIRM] |
| 2026-11-27 | 07_unclear_deadline.md | Draft said "I will send it [CONFIRM: when]" (promises to send; only the timing was left open) | The whole commitment inside [CONFIRM] | Same SKILL.md fix: the whole commitment goes inside [CONFIRM], not just the detail |
| 2026-11-27 | 03, 09 | The checker flagged real email dates in summaries ("December 9", "Wednesday 4 pm") as unquoted | Only deadlines need quotes; dates from the email are fine | CHECKER.md check 6: "no invented dates" now means "in the email", and only Deadline lines need quotes |
| 2026-11-27 | 04, 05 | In test mode MailMind read all the files at once, so the ads were opened | Ads are never opened | SKILL.md test mode: read each file on its own; ads' headers only |
| 2026-11-28 | break-it tests | check_triage.sh kept the command open for the full timeout (up to 15 min) after the checker had already finished | The command ends when the checker ends | Watchdog now checks every second and exits once the checker is done; output no longer held open |
