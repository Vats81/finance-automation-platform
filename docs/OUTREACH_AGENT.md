# Outreach agent

Writes to prospects on its own: picks who is due, drafts the email, and stops when they reply, opt out or
bounce. Admin -> Outreach agent.

## How it sends

The app decides and drafts; `frontend/public/outreach-connector.gs`, running in the owner's Gmail, sends.
It does not use the app's email provider: Resend forbids cold outreach and can close the account, which would
also stop password resets and notifications.

## Set up (once)

1. Server: set `OUTREACH_KEY` to a long random value (`python -c "import secrets; print(secrets.token_urlsafe(32))"`).
   `FRONTEND_BASE_URL` must be the website address, because the unsubscribe link is built from it.
2. Admin -> Outreach agent: paste prospects, check the wording, press Preview.
3. script.google.com: new project, paste the connector, add the script property `OUTREACH_KEY`.
4. Run `test()` (a sample to you only), then `install()`.
5. Turn the agent on.

## Rules

- Off until switched on. Weekdays only (India time). Daily limit 1-50, default 8.
- A person is claimed before the email goes out, so a crash never sends twice. An unconfirmed send shows as
  "Unconfirmed" and is not retried.
- Anyone the Gmail account has already written to is skipped.
- At most one follow-up, off by default. It depends on the connector seeing replies, so replies must arrive in
  the same Gmail account. A reply from a different address has to be marked "Replied" by hand.
- Every email ends with an unsubscribe link. Opted-out records can't be removed, so they can't be re-added.
- AI (off by default) writes only one opening line from the prospect's note. Lines with numbers or links are
  dropped. With no AI provider, or if it fails, the email goes without the line.
- A restored database with `DISABLE_EXTERNAL_SIDE_EFFECTS` on hands out no emails.

## Publishing

Migration `0039b` follows `0039a`. When Phase 3 is published, point its first migration's `down_revision` at
`0039b`.
