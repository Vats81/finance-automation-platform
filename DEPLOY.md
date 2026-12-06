# Deploying for friend testing

This gets the app onto a real public URL: **Render** for the backend + Postgres,
**Vercel** for the frontend. Both are free-tier and deploy straight from a GitHub
repo. Account creation and dashboard clicks below are yours to do (nobody but
you can create accounts on these services) — everything else was prepared for
you already.

**Known limitations of this setup** (fine for a testing round, not a permanent home):
- No real outbound email is configured, so the real "verify your email" link
  a stranger would get from Sign Up is never actually delivered — it only gets
  logged to Render's console. That's why the test accounts below are
  pre-verified via a seed script instead of the real signup form.
- Render's free web service spins down after ~15 minutes idle — the first
  request after a quiet period can take 30-50 seconds to wake back up.
- Render's free Postgres is retired after 30 days. Fine for a short test
  round; ask if you want it moved somewhere longer-lived later.
- AI Assistant / Insights / Receipt scanner and WhatsApp delivery stay on
  their "not configured" fallback messages unless you later add a real
  `ANTHROPIC_API_KEY` / Twilio credentials directly in Render's own env var
  UI — those are never handled by anyone but you.

## 1. Push this repo to GitHub

Create an empty repo on GitHub (any visibility), then hand the URL back so it
can be pushed.

## 2. Postgres on Neon, backend on Render

**Use Neon (or another host with a permanent free tier) for the database, not
Render's own free Postgres.** Render's free Postgres expires after 30 days and
is then deleted, which means rebuilding the database and re-seeding every
month, and a free instance eventually goes dark without warning (this took the
backend offline for weeks in October 2026).

1. Create a free [Neon](https://neon.com) account (no credit card) and a
   project. Pick the AWS region nearest your Render service (Render's Oregon
   = AWS `us-west-2`).
2. Click **Connect** on the project and copy the **direct** connection string
   (untick "Connection pooling" so the host has no `-pooler` in it). Paste it
   as-is — scheme and TLS parameters are converted automatically. Neon's free
   plan is permanent, scales to zero after 5 idle minutes (the first query
   after that takes about a second), and includes 1 GB and 100 compute
   hours/month. Don't point an uptime monitor at `/health` — see section 10.
   *(Alternative: Render Postgres — **New → PostgreSQL**, then its Internal
   Database URL if the backend is in the same region — but it expires every
   30 days.)*
3. **New → Web Service**, connect the GitHub repo. On the creation form,
   explicitly set **Language** to **Docker** (don't let it auto-detect —
   it can guess wrong on a monorepo). **Root Directory**: `backend`.
   **Dockerfile Path**: leave blank/default — resolves to `backend/Dockerfile`
   once Root Directory is set. **Instance Type**: Free.
4. Leave the **Docker Command** field **blank**. Migrations-then-start is
   already baked into `backend/Dockerfile`'s own `CMD`
   (`alembic upgrade head && uvicorn ...`) — Render's Docker Command
   override field doesn't reliably pass shell operators like `&&` through
   no matter how it's quoted, so don't fight it; the Dockerfile's default
   command already does the right thing. Set **Health Check Path** to
   `/health`. It returns **200** (`healthy`, or `degraded` when only Redis —
   never deployed here — is down) and **503** only when Postgres can't be
   reached, with the reason in the response body
   (`"postgres": "error: ..."`). Set `REDIS_REQUIRED=true` only if you run
   Redis-dependent workers.
5. Add these environment variables:

   | Key | Value |
   |---|---|
   | `APP_ENV` | `production` |
   | `AUTH_DEV_MODE` | `false` |
   | `JWT_SECRET_KEY` | a long random string you generate yourself: `python -c "import secrets; print(secrets.token_hex(32))"`. **Never put the real value in the repo or in this document.** (An earlier version of this file contained a real key, and it remains in the git history — any deployment that used it must generate a new one; changing it signs everyone out.) |
   | `DATABASE_URL` | the connection string exactly as the provider gives it (e.g. Neon's `postgresql://user:pass@ep-….neon.tech/db?sslmode=require`). The `postgresql+asyncpg://` scheme and the driver-specific TLS parameter are set for you. |
   | `DATABASE_URL_SYNC` | *(leave unset)* — derived from `DATABASE_URL` for migrations. Set it only if migrations must use a different URL. |
   | `DATABASE_SSL` | *(optional)* TLS mode for the database. Leave unset: `*.neon.tech` and `*.render.com` hosts automatically get `require`; Render's short internal `dpg-...` names and local Postgres keep the driver default. Set it only to override (e.g. `disable`). `/health` shows the value in effect. |
   | `CORS_ALLOWED_ORIGINS` | leave as `http://localhost:3000` for now — comes back in step 4 below |
   | `FRONTEND_BASE_URL` | same, leave as-is for now |

6. Deploy. Once it's live, copy the service's public URL
   (`https://financeai-backend-xxxx.onrender.com`) — you'll need it next.

## 3. Frontend on Vercel

1. Create a free Vercel account.
2. Import the same GitHub repo, set the project's **root directory** to `frontend`.
3. Add environment variables:

   | Key | Value |
   |---|---|
   | `NEXT_PUBLIC_API_BASE_URL` | the Render backend URL from step 2.6 |
   | `NEXT_PUBLIC_AUTH_DEV_MODE` | `false` |

4. Deploy. Copy the resulting URL (`https://your-project.vercel.app`).

## 4. Wire the backend back to the frontend

Back in Render, edit the backend's env vars:
- `CORS_ALLOWED_ORIGINS` → the Vercel URL from step 3.4
- `FRONTEND_BASE_URL` → the same Vercel URL

Saving triggers an automatic redeploy.

## 5. Create the test accounts

Render's **free** plan doesn't include Shell access, so
`scripts/seed_demo_users.py` can't be run interactively there. Instead:

1. In Render, add a temporary env var `SEED_SECRET` set to any random
   string you pick (this disables/enables a one-time seeding endpoint —
   blank by default, so it's safe to leave the code in place).
2. Save (triggers a redeploy).
3. Visit this URL in your browser once (replace the secret with what you
   set):
   ```
   https://<your-backend-url>/internal/seed-demo-users?secret=<your-secret>
   ```
   It returns JSON listing which accounts were created **and the password of
   each one — shown only this once, so save it** (e.g. in a password
   manager) before closing the tab.
4. Optional but recommended: blank out `SEED_SECRET` again afterward to
   lock the endpoint back down.

(If you're on a paid Render plan with Shell access, `python scripts/seed_demo_users.py`
run from the Shell tab does the same thing and never needs the endpoint at all.)

This creates the accounts below, pre-verified. Safe to re-run — it skips
whatever already exists (and so doesn't show the password of an account
created on an earlier run).

| Email | Role |
|---|---|
| `admin@financeai.app` | Platform admin (`/admin`) |
| `friend1@financeai-test.app` … `friend5@financeai-test.app` | Regular users |

**Passwords are never written down in this repository** — it's public, and
these accounts exist on the live site (one is the platform admin). Each
account gets a random password, returned once by the seed call. To choose
them yourself instead, set `SEED_ADMIN_PASSWORD` (the admin) and/or
`SEED_USER_PASSWORD` (one shared value for the friend accounts) in Render
before seeding. Hand each friend their own login privately.

Each friend account lands on the onboarding screen on first login and creates
their own business from there — that flow is worth testing too, so it isn't
skipped.

## 6. Hand off both URLs

Send back the Render backend URL and the Vercel frontend URL so the deployed
app can be checked end-to-end (login as admin, login as a friend account,
confirm no console/CORS errors) before handing the Vercel link to friends.

## 7. Optional: turn on real integrations

Everything below is off by default (Console/no-op fallbacks) and turning
each one on is just adding env vars in Render — no code changes. Check
`/app/integrations` in the app to see live connected/not-configured status
for each.

**Outbound email** (real signup verification / password reset / report
delivery). **Use the Resend API, not SMTP** — Render (and several other
free-tier hosts) silently block outbound SMTP ports, so an SMTP host/port/
credentials setup will time out no matter how correct it is. [Resend](https://resend.com)'s
HTTPS API sidesteps that entirely:

| Key | Value |
|---|---|
| `RESEND_API_KEY` | your Resend API key (`re_...`) |
| `SMTP_FROM_ADDRESS` | an address on your verified sending domain (still used as the "From" address for Resend-sent mail) |

(If you're deploying somewhere that doesn't block outbound SMTP, the
`SMTP_HOST`/`SMTP_PORT`/`SMTP_USERNAME`/`SMTP_PASSWORD` vars still work as
a fallback — `RESEND_API_KEY` takes priority over them when both are set.)

_No sending domain yet?_ Resend's shared/sandbox key only delivers to your
own verified address, so friends' signup-verification emails never arrive
and they can't log in. Until you verify a real domain, set
`AUTH_AUTO_VERIFY_EMAIL=true` — new signups are then created
already-verified and can log in straight away. Flip it back to `false`
(or drop it) once real email works.

**WhatsApp delivery** (via [Twilio](https://twilio.com) — start with their
free WhatsApp Sandbox):

| Key | Value |
|---|---|
| `WHATSAPP_PROVIDER` | `twilio` |
| `TWILIO_ACCOUNT_SID` | from the Twilio Console |
| `TWILIO_AUTH_TOKEN` | from the Twilio Console |
| `TWILIO_WHATSAPP_FROM` | your Twilio WhatsApp number, e.g. `+14155238886` |

**AI Assistant / Insights / Forecasting / Receipt Scanner** — pick one provider.

_Free, no credit card_ (via [Groq](https://console.groq.com)):

| Key | Value |
|---|---|
| `AI_PROVIDER` | `groq` |
| `GROQ_API_KEY` | your API key from console.groq.com |
| `GROQ_MODEL` | `openai/gpt-oss-120b` (default) — Assistant / Insights / Forecasting |
| `GROQ_VISION_MODEL` | `qwen/qwen3.8-27b` (default) — Receipt Scanner |

Groq changes its hosted model list fairly often — if a call 404s with a
`model_not_found` error, list the current ids with
`curl -s https://api.groq.com/openai/v1/models -H "Authorization: Bearer $GROQ_API_KEY"`
and update the two vars above (`GROQ_MODEL` needs `tools` in its
`supported_features`; `GROQ_VISION_MODEL` needs `image` in
`input_modalities`).

_Paid_ (via [Anthropic](https://console.anthropic.com)):

| Key | Value |
|---|---|
| `AI_PROVIDER` | `anthropic` |
| `ANTHROPIC_API_KEY` | your API key |
| `ANTHROPIC_MODEL` | `claude-sonnet-5` (already the default) |

**Subscription billing** (via [Stripe](https://dashboard.stripe.com/register) —
stay in **Test mode** first, no real money involved):

1. **Products** → create "Starter" and "Pro" recurring prices, copy each
   **Price ID** (`price_...`).
2. **Developers → API keys** → copy the **Secret key** (`sk_test_...`).
3. **Developers → Webhooks** → add an endpoint at
   `https://<your-backend-url>/api/v1/billing/webhook`, subscribed to
   `checkout.session.completed`, `customer.subscription.updated`, and
   `customer.subscription.deleted` → copy its **Signing secret** (`whsec_...`).

| Key | Value |
|---|---|
| `STRIPE_SECRET_KEY` | your `sk_test_...` (or `sk_live_...` once ready for real charges) key |
| `STRIPE_WEBHOOK_SECRET` | your `whsec_...` signing secret |
| `STRIPE_PRICE_ID_STARTER` | the Starter price id |
| `STRIPE_PRICE_ID_PRO` | the Pro price id |
| `STRIPE_PRICE_ID_PERSONAL` | the price id for a personal account's paid plan (Plus) |
| `STRIPE_PRICE_ID_FIRM_GROWTH` | the price id for an accounting firm's Growth plan |
| `STRIPE_PRICE_ID_FIRM_PRACTICE` | the price id for an accounting firm's Practice plan |

Once set, a business owner sees real "Upgrade to Starter/Pro" buttons on
`/app/settings` instead of the free unpaid plan selector, and plan changes
sync automatically via the webhook. Test with Stripe's published test card
`4242 4242 4242 4242` (any future expiry/CVC) before ever using a real card.

**Error tracking** (via [Sentry](https://sentry.io) — free tier available):

| Key | Value |
|---|---|
| `SENTRY_DSN` | your project's DSN from Sentry's onboarding flow |

Leave blank to disable entirely (the default) — no code changes needed
either way.

## 8. Backups

**Automated** — `.github/workflows/backup.yml` runs daily (03:17 UTC), plus
on-demand from the Actions tab ("Run workflow"). It logs in as a platform
admin, calls `GET /api/v1/admin/backup`, checks the JSON has all ten
tables, encrypts it with GPG/AES-256, and uploads it as a 90-day artifact.
Encryption is not optional here: this repo is public and artifacts on a
public repo are world-downloadable, and the dump contains customer PII.

Set these once in **Settings → Secrets and variables → Actions**:

| Secret | Value |
|---|---|
| `BACKUP_ADMIN_EMAIL` | a platform-admin account's email (e.g. the seeded `admin@financeai.app`) |
| `BACKUP_ADMIN_PASSWORD` | that account's password |
| `BACKUP_ENCRYPTION_PASSPHRASE` | any strong passphrase — **store it somewhere safe; without it the backups are unreadable** |

Optional variable `BACKUP_API_BASE_URL` overrides the default Render API URL.

GitHub disables scheduled workflows after 60 days of no repo activity — if
commits go quiet, re-enable it from the Actions tab.

**Restore** — download the artifact from the workflow run, then:

```
gpg --batch --yes --passphrase '<passphrase>' --decrypt backup-XXXX.json.gpg > backup.json
```

It's a logical backup (JSON, not a SQL dump), restored by reading the file
back in rather than piping into `psql`. Revisit with a real scheduled
`pg_dump` if this becomes a production system with significant customer
data.

## 9. Legal pages

`/terms` and `/privacy` are live with starter template content (clearly
marked as a draft, not legal advice) — have an actual lawyer review and
adapt them before relying on this with real customers.

## 10. Keeping the free backend awake

Render's free tier puts the backend to sleep after ~15 minutes without
traffic, and the first request afterwards takes a minute or more — long
enough that a login on a quiet site hits the frontend's 45s request
timeout (it shows "The server is taking too long to respond" and a retry
works). `.github/workflows/keep-alive.yml` pings `/health` every 5 minutes
so that doesn't happen. It needs no secrets.

- `/health` returns **200 `degraded`** here (Redis isn't running — expected)
  and 503 only when Postgres is unreachable. The ping counts the backend as
  awake when the response body is the app's own JSON, not by status code. It
  passes on `healthy`/`degraded` and fails (so GitHub notifies you, with the
  reason in the log) if the app never answers or answers `unhealthy` three
  times in a row — a backend that's up but can't reach its database counts as
  an outage.
- **Do not rely on this alone.** GitHub's scheduler is best-effort and, in
  practice here, far too imprecise for a 5-minute job: the daily backup
  workflow (cron 03:17 UTC) has consistently started ~6.5 hours late, and
  this workflow had run zero times 35 minutes after being added. A
  keep-alive needs a gap under ~15 minutes, so treat this as a backup. For
  a dependable one, add a free external uptime monitor (e.g. UptimeRobot or
  cron-job.org, 5-minute interval) pointed at
  `https://<your-backend>.onrender.com/ping`. **Use `/ping`, not `/health`**:
  `/ping` only checks the process is up, whereas `/health` runs a database
  query, and a monitor hitting it every 5 minutes would keep a scale-to-zero
  database (Neon's free plan) awake all month and burn its compute allowance.
  Use `/health` by hand when you want to know whether the database is
  reachable.
- Always-on consumes Render's free monthly instance hours (750h; one
  service 24/7 is ~744h). Those hours are shared across all free web
  services on the account — a second always-on service would exceed them.
- GitHub disables scheduled workflows after 60 days of no repo activity;
  re-enable from the Actions tab if that happens (same for the backup job).
- To stop it: disable the workflow in the Actions tab. Optional repository
  variable `KEEPALIVE_URL` overrides the default URL.

## 11. Demo-request form

The landing page (written for Indian shopkeepers, in English and Hindi) has an "Ask for a free invite" form
that posts to `POST /api/v1/contact`. It does not add anyone to the beta waitlist: to let someone in, send them
the `/beta` link, or invite them from the waitlist once they are on it.
Each submission is saved to the `contact_requests` table first (so a request
is never lost) and listed newest-first under **Admin → Demo requests**
(the sidebar link is "Demo requests"). To also be
emailed on each one, set in Render:

| Key | Value |
|---|---|
| `CONTACT_INBOX_EMAIL` | the address to notify. With Resend's sandbox key this must be the Resend account owner's own address; any other address needs a verified sending domain. |

If the email fails or no inbox is set, the request is still saved and shows
as "not emailed" in the admin list. The endpoint is public, so it has a
10/hour rate limit, length caps, and a hidden honeypot field that silently
drops bot submissions. The rate limit is per client address as the backend
sees it, which behind Render's proxy may be coarser than per visitor.
Requests are included in the encrypted backup (`contact_requests`).

## 12. Troubleshooting: the app is up but every request fails

Open `https://<your-backend>.onrender.com/health`. It answers even when the
database is unreachable (migrations are skipped rather than stopping the
server), and says why:

| `/health` says | Meaning / fix |
|---|---|
| `"postgres": "error: ...: SSL/TLS required"` | The database only accepts TLS connections. Render external hosts get TLS automatically; for any other host set `DATABASE_SSL=require` (or add `?ssl=require` to `DATABASE_URL` and `?sslmode=require` to `DATABASE_URL_SYNC`). Check `build.database_ssl_effective` in the same response to see what the running process is using, and `build.commit` / `build.started_at` to confirm which build is live and that it restarted. |
| `"postgres": "error: ... timed out"` / connection refused | The database is stopped, expired (Render's free Postgres lasts 30 days), or the host in `DATABASE_URL` is wrong. Check the instance in the Render dashboard. |
| password / authentication errors | `DATABASE_URL` has stale credentials, e.g. after the database was recreated. |
| no response at all | The service isn't running. Check the service's Logs in Render. |

If `status` is `"degraded"` the database is fine and only Redis (not used
here) is down, which is expected.


## 13. Beta hardening settings

| Variable | Default | Meaning |
|---|---|---|
| `ENABLE_LEGACY_AP_API` | `false` | Mounts the original AP-automation endpoints (`/vendors`, `/invoices`, `/payments`, `/purchase-orders`, `/approvals`, `/audit-log`, `/me`, `/users`). They are not scoped to a business and use Entra sign-in, so they stay off for the SMB product. |
| `REGISTRATION_REQUIRES_INVITE` | `false` | Private beta switch. When `true`, only an email moved to **Invited** (or Onboarded) on the beta waitlist can create an account; everyone else gets a 403 explaining sign-up is by invitation. Invited people move to Onboarded automatically when they sign up. See `docs/BETA_OPERATOR_PLAYBOOK.md`. |
| `SUPPORT_EMAIL` | `support@finverlo.com` | Where replies to emails the app sends on your behalf (beta invitations) are directed, and the address quoted in them. |
| `SEND_AUTH_EMAILS_INLINE` | `true` | The API sends the password-reset email itself. The hosted beta runs no Celery worker or outbox relay, so an email queued behind them would never go out. Set to `false` only if you run both, or each email is sent twice. Sign-up verification is separate: while `AUTH_AUTO_VERIFY_EMAIL` is on, accounts are verified automatically and no verification email is sent. |
| `DISABLE_EXTERNAL_SIDE_EFFECTS` | `false` | Set to `true` only in an isolated restore/drill environment. Email and WhatsApp become log-only and Stripe keys are blanked, so a restored copy can never contact customers or charge anyone. |

Migration `0022` (the per-business audit trail) runs automatically at
container start like every other migration.

Backups, monitoring and the restore drill are described in
[`docs/RECOVERY_RUNBOOK.md`](docs/RECOVERY_RUNBOOK.md). To enable the monthly
drill add the repository secret `DRILL_DATABASE_URL` (a separate empty database
whose name contains `drill`).


## 14. Account types

Finverlo has three kinds of account. The user picks one on the first screen after
signing up; no setting is needed to turn any of them on.

| Kind | What it is | How it is stored |
|---|---|---|
| **Business** | Sales, expenses, purchases, stock, customers, vendors, reports. | A `businesses` row with `kind = business`. |
| **Accounting firm** | A firm with its own staff (owner, admin, accountant, viewer) that creates and manages client businesses. Staff reach a client through their firm role; there is no per-client invitation. | `firms`, `firm_memberships`, and `businesses.firm_id` on each client. Access is evaluated on every request in `require_business_role`, so removing or suspending a staff member cuts off every client at once. |
| **Personal** | One person's income, spending and monthly category budgets. Sharing with a partner uses the normal team roles (a viewer can look but not change). | A `businesses` row with `kind = personal`, plus `incomes` and `budgets`. Spending reuses `expenses`. |

Notes:

- Income and budget endpoints return 422 on a business workspace, and the
  business-only screens are hidden in a personal workspace.
- The AI assistant's `get_business_summary` tool answers in personal terms
  (income, spending, saved, budget progress for one month) for a personal workspace.
- Firm roles map to business roles as: firm owner/admin → business admin (never
  owner), accountant → accountant, viewer → viewer. A client's owner keeps the
  owner role and the plan; a firm cannot change a client's plan.
- Migrations `0027` (firms, `kind`) and `0028` (incomes, budgets) run at container start.
- Firm-level actions (create the firm, invite, re-role or remove staff, add or release a
  client) are recorded in `firm_audit_events` and shown to the firm's owner and admins on the
  Staff page. Work inside a client's books is in that client's own audit trail, with the
  actor role `firm_<role>`. Migration `0029` adds the table.
- An existing business owner can set up a firm from Settings → Accounting firm.
- A platform admin can delete a firm (`DELETE /admin/firms/{id}`, refused while it still has
  client businesses) and set a temporary password for a locked-out user.

### What each account type includes

| | Free | Paid |
|---|---|---|
| **Business** | 10 team members (raised for the private beta) | Starter 10, Pro 20 team members |
| **Accounting firm** | 2 client businesses, 10 staff (staff raised for the beta) | Growth: 15 clients, 10 staff. Practice: 50 clients, 15 staff |
| **Personal** | 1 personal workspace per person, 5 budgets, shared with 1 other person | Plus: unlimited budgets, shared with up to 4 others |

The firm is the subscriber, not each client: a client business a firm manages needs no plan of its
own. Limits only stop *adding* more. A firm that downgrades or whose subscription lapses keeps
every client and staff member it already has. The numbers live in
`backend/app/firms/application/plan_limits.py`, `backend/app/business/application/plan_limits.py`
and `backend/app/personal_finance/domain/rules.py` (the frontend mirrors them for display only).

**Prices are set in Stripe, not in code.** Create one recurring price per paid plan, put its id in
the matching variable above, and the Stripe webhook keeps plans in sync (a checkout, a plan change
and a cancellation all flow through the same `/billing/webhook`; a firm's checkout is recognised by
its `firm:` reference). Until `STRIPE_SECRET_KEY` is set, the whole product runs in beta mode: an
owner can switch plan directly on the Settings or firm Plan & billing page and no payment is taken.

## 15. Features for small businesses in India

All of these work for any business; they matter most for a rupee business with a GSTIN.

- **Invoice details** (Settings → Invoice details): GSTIN (checked, including its check character), address,
  state, PIN, phone, UPI ID. A GSTIN makes the business GST-registered and fixes its state. Migration `0033`.
- **GST on sales**: each line has a GST rate and an optional HSN/SAC code, and the sale has a place of supply
  (defaults to the customer's state, else the seller's). Tax is worked out per rate after the discount is shared
  over the lines, as CGST + SGST within the state and IGST between states. Migration `0034`. A sale with no
  rates behaves as before.
- **Invoice PDF**: `GET /businesses/{id}/sales/{sale_id}/invoice-pdf` (any member). A tax invoice when the
  lines carry GST, with both GSTINs, HSN, a GST summary per rate, the amount in words, and a UPI QR for the
  amount due. Amounts print as "Rs." because the built-in PDF fonts have no rupee sign.
- **Sending an invoice**: the sale page's *Send on WhatsApp* button makes a private link
  (`POST .../share-link`, migration `0035`) and opens WhatsApp with a ready message. The link opens the PDF with
  no sign-in at `{FRONTEND_BASE_URL}/i/<token>`; it is unguessable, only its hash is stored, it expires after 60
  days, and *Stop the invoice links I have sent* revokes them all. Voided invoices cannot be shared.
- **Quick sale** (`/app/sales/quick`) and **Udhaar** (`/app/udhaar`): a phone-friendly sale entry with the next
  invoice number filled in (GST invoices need a consecutive series), and a list of who owes what with a
  one-tap WhatsApp reminder.
- **Suppliers**: only a name is required (on the New vendor page, in the CSV import, or by naming one on a
  purchase). Email, tax ID and address are optional; a tax ID may be a GSTIN (check character verified), a PAN
  or a US EIN, and an address is all four parts or none. A supplier can be edited afterwards (name, email, tax ID, address); a saved EIN or PAN is shown masked, so it can be replaced or removed but not read back.
- **WhatsApp summary** (`/app/summary`): sales, expenses, profit and who owes you, for yesterday, today or the
  last 7 days. The *Send on WhatsApp* button works for everyone today: it opens WhatsApp with the text, no
  Twilio needed. Migration `0036` adds the per-business setting (off, daily, weekly).

### Sending the summaries automatically

Optional, and off until you set it up. A daily GitHub Actions job (`.github/workflows/send-summaries.yml`,
02:30 UTC = 08:00 in India) calls `POST /api/v1/internal/summaries/send`. The backend decides who is due and
never sends the same day's summary twice, so a late or repeated run is harmless. Daily businesses get
yesterday's numbers each morning; weekly ones get the last 7 days on Monday (or Tuesday if Monday was missed).

1. Pick a long random value and set it as `CRON_SECRET` in Render's environment **and** as the repository
   secret `CRON_SECRET` in GitHub (Settings → Secrets and variables → Actions). Until `CRON_SECRET` is set the
   endpoint answers 404, and the job reports that without failing.
2. Turn on Twilio WhatsApp (section 7). **Important:** WhatsApp only lets a business send free-form text to
   someone who messaged the number in the last 24 hours. A morning summary is almost always outside that
   window, so for real use you need an approved WhatsApp *message template* in Twilio and the sender changed to
   send it (`TwilioWhatsAppSender` currently sends plain text, which works in the Twilio sandbox after the
   recipient joins it, but is refused for normal customers). Until that is done, businesses use the button.
3. A business also needs a WhatsApp number saved in Settings (a 10-digit Indian number is read as +91).

Counted as revenue: the Overview, the trend chart and the summary count a sale before GST/tax (what was sold,
less any discount). The GST charged is reported on its own ("GST collected" on the Overview note and in the
summary message), and "to collect (udhaar)" still includes it, since the customer owes the full amount.
Expenses and purchases are still counted at what was paid, GST included.

### Hindi (and other languages)

The app can be switched between English and हिन्दी from the top bar (and on the sign-in and sign-up pages).
The choice is remembered on that device; a phone set to Hindi starts in Hindi. It covers the signed-in app
(business, personal and accounting-firm screens, including reports, purchases and bill scanning, inventory,
vendors, payments, data upload, Help and Settings), sign-in, sign-up, password and email verification,
onboarding, the first-visit tour, the page behind a customer's invoice link, the landing page and the beta form. Still in English:
terms and privacy, the platform admin pages, CSV export headings, and product and plan
names.

- All texts live in one file, `frontend/src/lib/i18n/messages.ts`, as `[English, Hindi]` pairs side by side. A
  text with no Hindi is a compile error, so nothing can ship half-translated. To translate a screen, replace its
  literals with `t("some.key")` (from `useT()`) and add the pair.
- **Please have a Hindi speaker read through `messages.ts`**: the translations were written by an AI and are
  everyday business Hindi, not checked by a native speaker.
- WhatsApp texts follow the language too: the ones the app writes for you to send (invoice link, udhaar
  reminder, summary preview) use the language you are viewing the app in, and the automatic summary uses the
  business's own setting (WhatsApp summary page → language of the automatic message; migration `0037`).
- Not translated: the invoice PDF (the built-in PDF fonts have no Devanagari, and invoices are normally in
  English anyway), AI Insights and AI Assistant answers, and text that comes from the server (error messages,
  notification messages, the details on the Integrations page, import row errors).

