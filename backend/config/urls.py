from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from apps.organizations.api import my_context, organization_branches, organization_branch_detail, organization_members, organization_member_status, create_organization, available_organization_users
from apps.accounts.auth_api import csrf_token, current_user, session_login, session_logout
from apps.organizations.api import my_permissions
from apps.accounts.role_api import organization_roles, assign_member_role
from apps.branches.access_api import member_branch_assignments
from apps.finance.api import bank_accounts_api, bank_transfer_api, bank_reconciliations_api, bank_reconciliation_action, cash_vouchers_api, cash_voucher_action, cashbox_internal_transfer_api, cashbox_counts_api, cashbox_count_action, cashbox_shifts_api, cashbox_shift_close, cashbox_shift_action, customers_api, customer_detail_api, exchange_rates_api, cashboxes_api, exchange_transactions_api, accounting_balances_api, accounting_journals_api, exchange_transaction_action, cashbox_balances_api, audit_events_api, cashbox_opening_balance_api, currencies_api, transaction_summary_api, dashboard_api
from apps.remittances.api import agents_api, remittances_api, remittance_action, agent_settlements_api, agent_settlement_action


def health_check(request):
    return JsonResponse({
        "project": "NEXORA SARAFI",
        "status": "ok",
        "message": "Backend is running",
    })


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/currencies/", currencies_api, name="currencies"),
    path("api/auth/csrf/", csrf_token, name="csrf-token"),
    path("api/auth/login/", session_login, name="session-login"),
    path("api/auth/me/", current_user, name="current-user"),
    path("api/auth/logout/", session_logout, name="session-logout"),
    path("api/me/context/", my_context, name="my-context"),
    path("api/organizations/", create_organization, name="create-organization"),
    path("api/me/permissions/", my_permissions, name="my-permissions"),
    path("api/organizations/<uuid:organization_id>/roles/", organization_roles, name="organization-roles"),
    path("api/organizations/<uuid:organization_id>/members/<uuid:membership_id>/roles/", assign_member_role, name="assign-member-role"),
    path("api/organizations/<uuid:organization_id>/members/<uuid:membership_id>/branches/", member_branch_assignments, name="member-branch-assignments"),
    path("api/organizations/<uuid:organization_id>/agents/", agents_api, name="organization-agents"),
    path("api/organizations/<uuid:organization_id>/remittances/", remittances_api, name="organization-remittances"),
    path("api/organizations/<uuid:organization_id>/agent-settlements/", agent_settlements_api, name="agent-settlements"),
    path("api/organizations/<uuid:organization_id>/agent-settlements/<uuid:settlement_id>/action/", agent_settlement_action, name="agent-settlement-action"),
    path("api/organizations/<uuid:organization_id>/remittances/<uuid:remittance_id>/action/", remittance_action, name="remittance-action"),
    path("api/organizations/<uuid:organization_id>/customers/", customers_api, name="organization-customers"),
    path("api/organizations/<uuid:organization_id>/customers/<uuid:customer_id>/", customer_detail_api, name="organization-customer-detail"),
    path("api/organizations/<uuid:organization_id>/rates/", exchange_rates_api, name="organization-rates"),
    path("api/organizations/<uuid:organization_id>/cashboxes/", cashboxes_api, name="organization-cashboxes"),
    path("api/organizations/<uuid:organization_id>/banks/", bank_accounts_api, name="organization-banks"),\n    path("api/organizations/<uuid:organization_id>/cash-vouchers/", cash_vouchers_api, name="cash-vouchers"),\n    path("api/organizations/<uuid:organization_id>/cash-vouchers/<uuid:voucher_id>/action/", cash_voucher_action, name="cash-voucher-action"),
    path("api/organizations/<uuid:organization_id>/banks/transfers/", bank_transfer_api, name="bank-transfers"),
    path("api/organizations/<uuid:organization_id>/banks/reconciliations/", bank_reconciliations_api, name="bank-reconciliations"),
    path("api/organizations/<uuid:organization_id>/banks/reconciliations/<uuid:reconciliation_id>/action/", bank_reconciliation_action, name="bank-reconciliation-action"),
    path("api/organizations/<uuid:organization_id>/cashboxes/internal-transfer/", cashbox_internal_transfer_api, name="cashbox-internal-transfer"),
    path("api/organizations/<uuid:organization_id>/cashboxes/counts/", cashbox_counts_api, name="cashbox-counts"),
    path("api/organizations/<uuid:organization_id>/cashboxes/shifts/", cashbox_shifts_api, name="cashbox-shifts"),
    path("api/organizations/<uuid:organization_id>/cashboxes/shifts/<uuid:shift_id>/close/", cashbox_shift_close, name="cashbox-shift-close"),
    path("api/organizations/<uuid:organization_id>/cashboxes/shifts/<uuid:shift_id>/action/", cashbox_shift_action, name="cashbox-shift-action"),
    path("api/organizations/<uuid:organization_id>/cashboxes/counts/<uuid:count_id>/action/", cashbox_count_action, name="cashbox-count-action"),
    path("api/organizations/<uuid:organization_id>/dashboard/", dashboard_api, name="organization-dashboard"),
    path("api/organizations/<uuid:organization_id>/transactions/", exchange_transactions_api, name="organization-transactions"),
    path("api/organizations/<uuid:organization_id>/accounting/balances/", accounting_balances_api, name="accounting-balances"),
    path("api/organizations/<uuid:organization_id>/accounting/journals/", accounting_journals_api, name="accounting-journals"),
    path("api/organizations/<uuid:organization_id>/reports/transactions/summary/", transaction_summary_api, name="transaction-summary-report"),
    path("api/organizations/<uuid:organization_id>/cashboxes/balances/", cashbox_balances_api, name="cashbox-balances"),
    path("api/organizations/<uuid:organization_id>/cashboxes/<uuid:cashbox_id>/opening-balance/", cashbox_opening_balance_api, name="cashbox-opening-balance"),
    path("api/organizations/<uuid:organization_id>/audit-events/", audit_events_api, name="organization-audit-events"),
    path("api/organizations/<uuid:organization_id>/transactions/<uuid:transaction_id>/action/", exchange_transaction_action, name="exchange-transaction-action"),
    path("api/organizations/<uuid:organization_id>/branches/<uuid:branch_id>/", organization_branch_detail, name="organization-branch-detail"),
    path("api/organizations/<uuid:organization_id>/available-users/", available_organization_users, name="available-organization-users"),
    path("api/organizations/<uuid:organization_id>/members/", organization_members, name="organization-members"),
    path("api/organizations/<uuid:organization_id>/members/<uuid:membership_id>/status/", organization_member_status, name="organization-member-status"),
    path(
        "api/organizations/<uuid:organization_id>/branches/",
        organization_branches,
        name="organization-branches",
    ),
]
