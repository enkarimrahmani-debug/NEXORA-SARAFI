# Bank statement reconciliation

The **Bank statement reconciliation** page records a bank statement's closing balance and compares it with the organization's posted bank ledger balance as of the statement date.

## Workflow
1. A user with `accounting.post` access selects an active bank account, statement date, and closing balance.
2. The server snapshots posted journal entries for that bank account up to the statement date and calculates the difference.
3. A different user with branch access and `accounting.post` permission reviews the reconciliation.
4. Approval is allowed only when the statement and ledger balances match exactly and the ledger snapshot has not changed since creation.
5. Unmatched statements remain pending. Record and post missing bank transactions (for example, fees or interest) through the appropriate accounting workflow, then create a fresh reconciliation. The system does not automatically post an unexplained difference to income or expense.
6. Creation and approval are recorded in the organization audit chain.

## API
- `GET /api/organizations/{organization_id}/banks/reconciliations/`
- `POST /api/organizations/{organization_id}/banks/reconciliations/` with `bank_account_id`, `statement_date` (YYYY-MM-DD), `statement_balance`, and optional `note`.
- `POST /api/organizations/{organization_id}/banks/reconciliations/{reconciliation_id}/action/` with `{"action":"approve"}`.

## Integrity
- Records are immutable through the normal model and queryset APIs.
- A creator cannot approve their own reconciliation.
- Tenant and branch access are checked on both creation and approval.
- Database constraints ensure the stored difference equals statement balance minus book balance and only a zero-difference record can be marked reconciled.
- This is a balance-level reconciliation, not yet line-by-line matching or direct bank-feed import.
