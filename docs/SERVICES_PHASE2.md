# Automation services: Phase 2 (delivery)

Same branch, `feature/services-phase1`. Not merged, not deployed.

## Scope

| Built | Not built |
|---|---|
| Business details (legal name, address, GSTIN, payment instructions) | Online payment collection: payments are recorded by hand |
| Clients (made from a lead or added by hand) | AI-written proposals: a rule-based draft from the lead and price list, which costs nothing and is always reviewed |
| Projects with status and a note to the client | Recurring maintenance billing, MRR (Phase 3) |
| Quotations: draft, review, issue, accept or decline, withdraw, PDF | Time tracking, milestones with approvals |
| Invoices: draft, issue, void, manual payments, balance, PDF | Support tickets (Phase 3) |
| Client portal: own projects, quotations (accept or decline), invoices, PDFs | E-invoicing / e-way bill |
| Audit trail of every change | |

## Rules

- Money is whole paise in the API. GST is one percentage per document, applied to the subtotal and rounded half up.
- A quotation or invoice cannot be issued until the business details have a legal name. Numbers
  (`Q-2026-0001`, `INV-2026-0001`) are given at issue, so deleted drafts leave no gaps.
- Issued documents cannot be edited. A quotation is withdrawn and replaced; an invoice with no payments is voided.
- A payment cannot exceed the balance.
- Client portal access is a link between an existing login and a client, made by an admin. Every portal query is
  limited to that client; another client's document answers "not found".
- Nothing is emailed. Telling a client a document is ready is done by you.

## Tables (migration 0039, new only)

`service_business_profile`, `service_clients`, `service_client_users`, `service_projects`, `service_quotes`,
`service_invoices`, `service_payments`, `service_events`.

## Checklist

- [x] Backend: money and document rules, store, use cases, routes, PDF
- [x] Migration 0039 up and down on Postgres; whole chain applied to an empty database
- [x] Tests: totals, transitions, isolation between clients, admin-only, PDF, database store (19 unit, 1 database;
      backend 1024 unit tests pass; frontend 10 tests pass)
- [x] Admin: business details, clients, projects, quotations, invoices (and "Make a client" / "Draft a quotation" on a lead)
- [x] Client portal
- [x] Checked in a browser with two clients and two logins (local, sending switched off)

## What was checked in the browser

Business details saved; two clients with a login each; a quotation drafted, issued, answered by its client, turned
into an invoice, issued, part-paid (an over-payment was refused). The second client saw nothing of the first's
documents and got "not found" on the first client's PDF and accept call; a client login got 403 on admin calls; a
login linked to no client got the honest "not linked" page. The six new screens have no sideways overflow at 375px.

## Known issues and limits

- Not deployed. Migration 0039 runs on Render at the next start after the branch is merged.
- Nothing is emailed: you tell a client yourself that a document or login is ready.
- A client must first create a login at /app/signup (private beta may require an invite), then an admin links it.
  There is no way yet to remove a client.
- The default terms ("50% to start, 50% on delivery...") and the invoice layout are working text, not legal advice.
  Have your accountant confirm what a GST invoice must show before the first real one; the PDF says "TAX INVOICE"
  only when a GSTIN is saved.
- One GST rate per document; no discounts, no part-delivery invoices, no credit notes, no e-invoicing.
- Money figures are what you have recorded, not a bank balance.
- Phase 3 (templates, integrations, monitoring, maintenance plans, MRR, support tickets) is not built.
- Two integration tests of the backup export only pass on an empty, fully migrated database; they fail if it holds
  other users (as my local test database now does). They pass on a fresh one.
