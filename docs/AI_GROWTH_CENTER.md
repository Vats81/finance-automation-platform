# AI Growth Center

Five agents that help Finverlo find and win customers. Admin -> AI Growth Center, platform administrators only.
It keeps its own tables (`growth_*`) and never reads customers' business data.

Everything starts **switched off** and in **draft** mode. Nothing is sent until you turn the Outreach Agent on
and choose a sending mode.

## How it fits together

| Part | Where |
| --- | --- |
| Agents | `backend/app/growth/agents/` |
| Queue, schedule, retries, run history | `backend/app/growth/engine.py` |
| AI providers, budgets, cost | `backend/app/growth/ai.py` |
| Safe website reading and search | `backend/app/growth/web.py` |
| Admin and connector APIs | `backend/app/growth/api/` |
| Screens | `frontend/src/app/admin/growth/` |
| Gmail and Calendar | `frontend/public/outreach-connector.gs` |

Flow: research and imports make **leads** -> qualified leads get **draft emails** -> you approve (or
autonomous mode) -> the Gmail connector sends them -> replies are read and sorted -> interested people become
**opportunities** -> the Sales Agent drafts replies for your approval -> the Business Manager reports.

| Agent | Runs (India time) | Can do on its own |
| --- | --- | --- |
| Lead Generation | weekdays 6:00 | find and score leads |
| Outreach | weekdays 7:00 | write emails; send only in approval or autonomous mode |
| Sales | every 30 min, 9:00-18:00 | draft replies and suggest actions; every send needs approval |
| Market Intelligence | Mondays 6:00 | research; changes nothing |
| Business Manager | daily 8:00 | reports and action list; sends only the report to your address |

## Set up

1. **Server (Render):** set `FRONTEND_BASE_URL` to the website address (unsubscribe links use it) and
   `OUTREACH_KEY` to a long random value:
   `python -c "import secrets; print(secrets.token_urlsafe(32))"`
2. **Gmail connector:** in the mailbox that should send, open script.google.com, paste
   `outreach-connector.gs`, add the script property `OUTREACH_KEY`, run `test()`, then `install()`.
   If you installed the first version, **replace the code and run `install()` again**.
3. **Sender:** Settings -> "Only send from this email domain" is `finverlo.com`. Until you have an
   `@finverlo.com` mailbox, nothing is sent; clear the box only if you choose to send from Gmail.
4. Turn on the Outreach Agent, review the drafts, then pick "approval" or "autonomous".

### Optional connections

| Variable | What it unlocks | Without it |
| --- | --- | --- |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY`, `OPENROUTER_API_KEY`, `GROQ_API_KEY`, `LOCAL_AI_BASE_URL` (+ `LOCAL_AI_API_KEY`) | personalised lines, reply drafts, better research | rules and templates only |
| `AI_PROVIDER` | the default provider for agents set to "Server default" | no AI unless an agent names one |
| `TAVILY_API_KEY` | web search for leads and research | only the websites you list are read |
| `CRON_SECRET` (server and GitHub) | `growth-tick.yml` wakes a sleeping server | relies on the server being awake |
| `GROWTH_SCHEDULER=false` | turns off the in-server scheduler | on by default |

AI providers are paid services (some have free tiers). Budgets are per agent and overall; a single call
estimated above your threshold waits for approval. Claude's default model is `claude-opus-5-6`, with
Anthropic's server-side fallback enabled; that model requires 30-day data retention on the account.

## Safety

- **Emergency stop** (top of every Growth Center screen) halts all agents and all sending.
- An email is claimed before it is handed to Gmail, so a crash never sends it twice. One that is not confirmed
  is not retried.
- Every email ends with an unsubscribe link. Opt-outs and bounces are permanent.
- A restored database with `DISABLE_EXTERNAL_SIDE_EFFECTS` on hands out no email.
- Text from websites and emails is passed to AI as untrusted data. AI output never sends anything or changes a
  price: drafts with unapproved prices or promises are discarded, and sends wait for approval.
- The website reader refuses private network addresses, obeys robots.txt and skips social and listing sites.

## Known limitations

- Gmail reports no "delivered" status. "Sent" means your mailbox accepted it.
- Replies must arrive in the sending mailbox. One from a different address has to be marked by hand.
- Lead discovery reads company websites. It does not verify that an email address can receive mail.
- Unsolicited email can be marked as spam and can get a mailbox limited. Keep volumes low and follow the
  law where the recipient is.
- Calendar invites go through the same Google account as the connector.
- The browser import reads `.xlsx` and `.csv`, not the old `.xls`.

## Publishing

Push to `main`. Render runs `alembic upgrade head`, which applies `0039c`: it creates the `growth_*` tables
and copies the first agent's prospects, send history, opt-outs and saved wording. The old `outreach_*` tables
are left in place. Contacts copied from the first agent are scored 60 and will be due follow-ups once you turn
sending on; review drafts first.

When Phase 3 is published, point its first migration's `down_revision` at `0039c`.
