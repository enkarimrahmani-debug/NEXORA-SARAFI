# Bank accounts and cash-to-bank transfers

Bank accounts are registered within an organization and assigned to one branch and one currency.

## Permissions and isolation
- Reading bank accounts requires `accounting.view`.
- Creating bank accounts and posting transfers requires `accounting.post`.
- Non-primary administrators only see and operate on assigned branches.
- Bank account numbers are never returned in full by the API; only the final four characters are shown.
- Bank account identity, branch, code, account number and currency are locked after the account has financial ledger history. Accounts are deactivated, not deleted.

## Ledger workflow
- A deposit transfers value from a cashbox to the bank account: debit `BANK:{bank_account_id}`, credit `CASHBOX:{cashbox_id}`.
- A withdrawal transfers value from the bank account to the cashbox: debit `CASHBOX:{cashbox_id}`, credit `BANK:{bank_account_id}`.
- Both endpoints require an active bank account, active cashbox, same branch, same currency, valid currency precision, and sufficient source balance.
- Each movement is a balanced posted journal and an append-only audit event. The API locks both source records during the operation.

## API
- `GET /api/organizations/{organization_id}/banks/` — list branch-scoped bank accounts and ledger balances.
- `POST /api/organizations/{organization_id}/banks/` — create an account. Body: `code`, `bank_name`, `account_name`, `account_number`, `branch_id`, `currency`.
- `POST /api/organizations/{organization_id}/banks/transfers/` — post a movement. Body: `bank_account_id`, `cashbox_id`, `direction` (`deposit` or `withdrawal`), `amount`, optional `description`.

## Scope
This increment records internal bank/cash movements and ledger balances. It does not yet import external bank statements, automatically match statement lines, or integrate with a bank's online API.
