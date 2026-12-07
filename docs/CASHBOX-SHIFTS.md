# Cashbox shift opening and closing

The cashbox shift workflow is available under **Finance → Cash shifts**.

1. A cashier opens a shift for an active cashbox. The system snapshots the posted ledger balance and prevents a second active shift for the same cashbox.
2. Only the user who opened the shift may submit its closing count.
3. The server calculates the expected closing balance from posted ledger entries and stores the physical count and difference.
4. A different user with branch access and `accounting.post` permission approves the closing.
5. The approval recalculates the ledger balance. If it changed after submission, approval is rejected and the cashier must submit a fresh count.
6. Shortages post a debit to `CASH_SHORTAGE` and a credit to the cashbox. Overages post a debit to the cashbox and a credit to `CASH_OVERAGE`. A zero difference closes without an unnecessary journal.
7. Opening, close submission and final approval are written to the audit chain.

## API
- `GET /api/organizations/{organization_id}/cashboxes/shifts/`
- `POST /api/organizations/{organization_id}/cashboxes/shifts/` with `cashbox_id` and optional `note`
- `POST /api/organizations/{organization_id}/cashboxes/shifts/{shift_id}/close/` with `counted_balance` and optional `note`
- `POST /api/organizations/{organization_id}/cashboxes/shifts/{shift_id}/action/` with `{"action":"approve"}`

## Integrity controls
Shift records cannot be deleted or directly edited through the normal model/queryset API. The only permitted instance transition is open to pending approval; the approval service performs the final pending-to-closed transition. Database constraints also validate the status-dependent fields and ensure the recorded difference equals counted minus expected balance.

This is not a full attendance or payroll timesheet. Shift schedules, staff attendance, denomination-level cash count, and automatic shift handover are separate future capabilities.
