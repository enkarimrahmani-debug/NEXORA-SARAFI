# Finance foundation

This increment establishes the initial multi-tenant financial domain:

- Global currency catalog.
- Organization/branch-scoped exchange rates.
- Organization-scoped customers and cashboxes.
- Exchange transaction records with draft/posted/reversed lifecycle fields.
- Append-only ledger entries and a journal posting service.
- Journal posting validates branch ownership and debit/credit equality separately for each currency, and writes all entries atomically.

## Important implementation boundaries

- Balances are not stored on cashboxes; they must be derived from posted ledger entries.
- Posted ledger entries cannot be edited or deleted through the model API. Corrections must use reversal journals.
- This is a domain foundation, not a complete financial workflow. Initial REST endpoints, draft/post/reversal lifecycle, cashbox balance derivation, and a hash-chained audit trail exist. Multi-person approval, reconciliation, database-level immutability, external audit checkpoints, and comprehensive production security testing remain outstanding.
- Generate migrations locally with `python manage.py makemigrations finance`, then apply with `python manage.py migrate`. These migrations have not been generated or tested in this commit.
- Before production use, add database-level immutability protections and test every financial posting path.


## Initial tenant-scoped API routes

All routes require an authenticated session and an active organization membership with the corresponding permission:

| Method | Route | Permission |
|---|---|---|
| GET, POST | `/api/organizations/{organization_id}/customers/` | `customers.view` / `customers.manage` |
| GET, POST | `/api/organizations/{organization_id}/rates/` | `rates.view` / `rates.manage` |
| GET, POST | `/api/organizations/{organization_id}/cashboxes/` | `cashboxes.view` / `cashboxes.manage` |
| GET, POST | `/api/organizations/{organization_id}/transactions/` | `transactions.view` / `transactions.create` |

List endpoints are bounded to 250 records per request. Search customers with `?q=`; filter rates or transactions with `?branch_id=`. Branch-scoped operations verify that the branch belongs to the organization and is assigned to the current member unless they are the primary administrator.

**Transaction creation currently creates a DRAFT only.** It does not post to the ledger, move cash, or finalize a financial operation. Posting and reversal APIs must be implemented only alongside fully specified accounting mappings and approval controls.

| GET | `/api/organizations/{organization_id}/accounting/balances/` | `accounting.view` |

The accounting balances endpoint derives debit, credit, and net debit totals from posted ledger entries, scoped to the member's permitted branches. It does not read or maintain mutable cached balances.


## Transaction lifecycle and cashbox balances

- Transaction drafts now require two different active cashboxes in the same organization and branch, each matching its transaction currency.
- `POST /api/organizations/{organization_id}/transactions/{transaction_id}/action/` with `{"action":"post"}` posts a draft transaction, requiring `accounting.post`.
- The posting operation creates a balanced journal in each currency and updates the transaction to POSTED atomically.
- The same endpoint with `{"action":"reverse","reason":"..."}` requires `transactions.reverse` and creates an opposite journal. The original journal and entries remain unchanged.
- `GET /api/organizations/{organization_id}/cashboxes/balances/` derives cashbox balances from posted ledger entries. It does not store a mutable balance on the cashbox record.

The current posting mapping uses a per-currency `FX_CLEARING` control account and cashbox-specific account codes. This is a foundational accounting mapping; production rollout still requires review against the exchange house's chart of accounts, buy/sell conventions, fees, and local accounting rules.


## Audit trail and financial record protection

Posting and reversal now append organization-scoped audit events. Events have a monotonically increasing per-organization sequence and a SHA-256 hash chain. The API verifies the complete organization chain and returns the first invalid event, if any:

`GET /api/organizations/{organization_id}/audit-events/` (requires `reports.view`).

Posted exchange transactions and posted journals reject ordinary model-level edits; financial transactions cannot be deleted. Django admin exposes posted transactions, journals, and audit events as read-only records. Reversal is recorded as a new opposite journal, leaving the original entries intact.

Hash chaining is tamper-evident, not a substitute for database permissions, external backups, key management, or independently stored signed checkpoints. Database administrators with unrestricted write access could rewrite a chain; production hardening must protect the audit tables and periodically export signed checkpoints.

- Cashbox opening balances can be recorded once through `POST /api/organizations/{organization_id}/cashboxes/{cashbox_id}/opening-balance/`, requiring `accounting.post`. The opening entry is journaled against `OPENING_BALANCE` and included in the audit chain.
- Exchange posting locks the relevant cashbox records and refuses to pay out more than the destination cashbox's ledger-derived available balance, reducing concurrent overspending risk.

## Currency catalog

The authenticated endpoint `GET /api/currencies/` returns the active shared currency catalog. A management command seeds the initial currencies commonly used by exchange businesses, including AFN, USD, EUR, PKR, IRR, AED, SAR, GBP, TRY, CNY, INR, CAD, AUD, CHF, RUB, KWD, QAR, and JPY. Run `python manage.py seed_currencies` after applying migrations. The catalog is shared across organizations; tenant-specific rates remain organization/branch scoped.

Customer records also support tenant-scoped retrieval and PATCH updates at `/api/organizations/{organization_id}/customers/{customer_id}/`. Updates validate customer status and organization-local customer-number uniqueness, and append an audit event.

A branch-scoped transaction summary is available at `GET /api/organizations/{organization_id}/reports/transactions/summary/` with optional `branch_id`, `from_date`, and `to_date` filters (ISO `YYYY-MM-DD`). It groups transaction counts and source/destination totals by kind, status, and currency pair.

Customer creation/update, exchange-rate creation, cashbox creation, and draft transaction creation are also written to the audit chain; financial writes and their audit events are grouped in database transactions where implemented.

The organization dashboard endpoint `GET /api/organizations/{organization_id}/dashboard/` returns tenant/branch-scoped transaction counts, active customer and cashbox counts, recent transactions, and latest exchange rates. Optional `branch_id` narrows branch-specific data while organization-wide customers and global rates remain visible.

Reversal locks the involved cashboxes and checks that the original source cashbox still holds the amount being returned. If those funds have already been spent, the reversal is rejected rather than silently creating a negative cashbox balance; an authorized adjustment workflow is needed first.

Transaction creation now checks the latest effective rate for the exact currency pair, preferring a branch-specific rate over an organization-wide rate. Staff without `rates.manage` must use the configured buy rate for BUY, sell rate for SELL, or one of those two rates for EXCHANGE. Users with rate-management permission can enter an approved override; this override is recorded in the transaction audit event.


## Dashboard financial snapshot

The organization dashboard also returns `cashbox_balances`: one row per accessible active cashbox, with branch, currency, and ledger-derived balance. Amounts are never combined across currencies. Transaction creation responses and their audit payloads indicate whether a privileged user used a rate override; overrides are not silent.

If a transaction is entered in the reverse direction of a configured currency pair, the API derives the reciprocal buy/sell rate using the corresponding opposite side of the stored pair. Branch-specific rates still take precedence over organization-wide rates.


## Audit event browsing

The audit-events endpoint supports bounded cursor pagination and exact filters:
- `limit` defaults to 50 and is capped at 200;
- `before_sequence` returns older events using the last sequence from the previous page;
- `action` and `entity_type` narrow the organization-scoped event stream.
The response includes `pagination.has_more` and `pagination.next_before_sequence`. Access remains permission-gated and branch-scoped for non-primary members. Integrity verification still checks the complete organization hash chain independently of the visible page.


## Ledger immutability protections

Posted ledger entries are append-only at the application layer. Instance-level save/delete and queryset-level update/delete/bulk_update operations are rejected; bulk creation into an already-posted journal is also rejected. Corrections must be represented by a separate reversal or adjustment journal. These protections are application-level safeguards and should be complemented by restricted database roles and database triggers in production, especially where direct SQL access is possible.
