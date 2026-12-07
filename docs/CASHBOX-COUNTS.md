# Physical cashbox count and reconciliation

The physical count workflow is available under **Finance → Cash count**.

## Workflow
1. A staff member with `cashboxes.manage` and `accounting.post` selects an active cashbox and enters the physically counted amount.
2. The server locks the cashbox row, calculates its book balance from posted ledger entries, and stores the book snapshot, counted amount, and difference in an immutable count session.
3. A different user with `accounting.post` and access to the branch reviews and approves the count. The creator cannot approve their own count.
4. Before approval, the server recalculates the book balance. If the ledger changed after the count, approval is rejected and a fresh count is required.
5. An overage posts a debit to the cashbox and a credit to `CASH_OVERAGE`. A shortage posts a debit to `CASH_SHORTAGE` and a credit to the cashbox. A zero difference is approved without creating an unnecessary journal.
6. Approval and count creation are recorded in the organization audit chain.

## API
- `GET /api/organizations/{organization_id}/cashboxes/counts/` — list branch-scoped counts.
- `POST /api/organizations/{organization_id}/cashboxes/counts/` — create a physical count. Body: `cashbox_id`, `counted_balance`, optional `note`.
- `POST /api/organizations/{organization_id}/cashboxes/counts/{count_id}/action/` — approve with `{"action":"approve"}`.

## Controls and limitations
- Count sessions are append-only at the application model layer; they cannot be edited or deleted through the normal model API.
- Maker-checker separation is enforced.
- Counts are single-currency per cashbox. The system does not yet include denomination-by-denomination entry or shift-close automation.
- For production deployment, enforce stronger database-level immutability and audit protections, and validate concurrency behavior against the selected PostgreSQL configuration.
