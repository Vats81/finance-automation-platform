# Automation services: Phase 1

Branch `feature/services-phase1`. Not merged, not deployed: pushing `main` deploys to production.

## Scope

| In Phase 1 | Later |
|---|---|
| Services home, products, 8 service pages, 8 industry pages, pricing, about, contact | Client portal (Phase 2) |
| Consultation request with preferred slot, acknowledgement and owner emails | Proposals and quotations, incl. AI drafting (Phase 2) |
| Lead scoring, lifecycle, follow-up dates, history, deletion | Projects, invoices, payments (Phase 2) |
| Admin: pipeline overview, leads, service prices | Revenue, MRR, renewals analytics (Phase 2-3) |
| 3 demos (invoice reading, spreadsheet report, email sorting) and an ROI calculator | The other 4 demos, reusable automation templates, monitoring (Phase 3) |

## Design

- Backend: one new bounded context, `app/services_crm`, with its own tables (`service_offerings`, `service_leads`,
  `service_lead_events`; migration 0038). No existing table, endpoint or permission changes.
- Public API: `GET /api/v1/services/offerings`, `POST /api/v1/leads`. Admin API (platform admin only):
  `/api/v1/admin/leads`, `/api/v1/admin/service-offerings`, `/api/v1/admin/pipeline`.
- Frontend: public pages share a server-rendered header and footer. The shopkeeper landing page moves unchanged
  to `/products/finance`. `/beta`, `/app/*`, `/admin/*` and `/i/*` keep their addresses.
- Demos run entirely in the visitor's browser: no upload, no AI call, no running cost. Each says it is rule-based.
- Page text for services and industries lives in `frontend/src/lib/site/`. Price, timeline and visibility of a
  service are edited in Admin; the code holds the fallback shown if the API is asleep.

## Completed (8 December 2026)

- [x] Backend module, migration 0038 (up and down), unit and database tests
- [x] Public pages, navigation, SEO (metadata, sitemap, robots)
- [x] Consultation form
- [x] Demos and ROI calculator, with tests for their logic (`npm test`)
- [x] Admin pipeline, leads, prices
- [x] Privacy page covers consultation requests and the demos
- [x] Checked on a local Postgres and in a browser: form to pipeline, stage move, notes, history, delete,
      price change, demos, calculator; public pages at 360px and 1280px without sideways scrolling

Not checked: real email delivery (sending was switched off locally), the scheduled reminder on GitHub, and the
live hosts.

## Before publishing (owner)

- [ ] Read the site and correct anything you cannot stand behind
- [ ] Confirm the service timelines (placeholders)
- [ ] Set `CONTACT_INBOX_EMAIL` (new enquiry emails) and `CRON_SECRET` on the API; add the `LEAD_REMINDER_URL`
      repository variable (`<api>/api/v1/internal/leads/remind`) for daily follow-up reminders
- [ ] Have the privacy text reviewed (the policy is still marked as a draft)
- [ ] Approve the merge to `main`

## Pending

- Phase 2: proposals and quotations, projects, client portal, invoices and payments, revenue analytics
- Phase 3: automation templates, integrations, monitoring, maintenance and support tickets
- Demos not built: document analysis, lead qualification, BI dashboard, knowledge assistant
- Online calendar booking: a visitor states a preferred slot and is told it is not confirmed
- Terms of Service describe the finance product only; services work is governed by each signed proposal

## Known issues and risks

- The home page changes audience, from shopkeepers to businesses buying automation. Outreach already sent points
  to `/beta`, which does not change.
- No customers, testimonials or results are claimed. Examples are labelled as demonstrations.
- Public forms rate-limit by the address the server sees. Behind the host's proxy that is probably the proxy, so
  the limit is shared by all visitors. This already affects the contact and waitlist forms.
- Integrations named on service pages are built per project; none is a built-in connector today.
- A saved price appears on the website within about five minutes, not immediately.
- `tests/integration/test_export_backup.py` fails on a database built without migrations (it predates this work).
