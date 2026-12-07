# Cash income and expense vouchers

The operating cash voucher workflow records ordinary cash income and expenses against an active cashbox. It is intentionally separate from foreign-exchange transactions and remittances.

## Workflow
1. A user with `accounting.post` access selects an active cashbox, chooses income or expense, enters an accounting category code, description, and amount.
2. The system creates an immutable pending voucher and writes an audit event. It does not change the cashbox balance at this stage.
3. A different authorized user with branch access reviews and approves the voucher.
4. Approval locks the cashbox, rechecks its current posted ledger balance, and rejects an expense if the cashbox does not have enough funds.
5. Approval posts a balanced double-entry journal and records the approver and a second audit event.

## Accounting entries
- Expense: debit `OPERATING_EXPENSE:{CATEGORY_CODE}`, credit `CASHBOX:{cashbox_id}`.
- Income: debit `CASHBOX:{cashbox_id}`, credit `OPERATING_INCOME:{CATEGORY_CODE}`.

Category codes are normalized to uppercase and limited to letters, numbers, underscores, and hyphens. Use consistent codes for the same accounting category.

## Permissions and integrity
- Listing requires `accounting.view`; creation and approval require `accounting.post`.
- Branch access and organization isolation are checked on both list and write paths.
- The voucher creator cannot approve their own voucher.
- Vouchers cannot be edited or deleted through the application model/queryset APIs. Posting is a controlled one-way transition.
- The journal is created atomically with the voucher state transition and audit event.
- Expenses require sufficient cashbox balance at approval time; income credits the selected cashbox.

## API
- `GET /api/organizations/{organization_id}/cash-vouchers/`
- `POST /api/organizations/{organization_id}/cash-vouchers/` with `kind` (`expense` or `income`), `category_code`, `description`, `amount`, and `cashbox_id`.
- `POST /api/organizations/{organization_id}/cash-vouchers/{voucher_id}/action/` with `{"action":"approve"}`.

## Current scope
This version covers cashbox-based vouchers in one currency per voucher. Bank-account vouchers, recurring expenses, a managed category catalogue, attachments/receipt uploads, cancellation and formal reversal workflows, tax treatment, and period-close controls are not included yet. Do not treat this as a complete tax or statutory accounting module.
