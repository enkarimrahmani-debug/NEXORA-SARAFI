from apps.accounts.models import MembershipRole, RolePermission
from apps.organizations.models import OrganizationMembership

# Permission codes are stable API identifiers. Add new codes here before exposing
# a corresponding operation in an API endpoint.
PERMISSION_CATALOG = {
    "dashboard.view": "View organization dashboard",
    "transactions.view": "View exchange transactions",
    "transactions.create": "Create exchange transactions",
    "transactions.reverse": "Reverse or correct posted transactions",
    "customers.view": "View customer records",
    "customers.manage": "Create and update customer records",
    "rates.view": "View exchange rates",
    "rates.manage": "Manage exchange rates and approve rate overrides",
    "cashboxes.view": "View cashboxes and balances",
    "cashboxes.manage": "Manage cashboxes",
    "accounting.view": "View accounting records",
    "accounting.post": "Post accounting entries",
    "reports.view": "View reports",
    "branches.view": "View permitted branches",
    "branches.manage": "Create and manage organization branches",
    "staff.view": "View organization staff",
    "staff.manage": "Add existing users and manage staff memberships",
    "roles.manage": "Create roles and assign permissions",
    "settings.manage": "Manage organization settings",
    "agents.view": "View organization agents",
    "agents.manage": "Create and manage organization agents",
    "remittances.view": "View permitted remittances",
    "remittances.create": "Create remittance requests",
    "remittances.approve": "Approve remittance requests",
    "remittances.pay": "Pay approved remittances",
    "agent_settlements.view": "View agent settlement records",
    "agent_settlements.create": "Create agent settlement requests",
    "agent_settlements.approve": "Approve and post agent settlements",
}


def active_membership(user, organization_id):
    if not user or not user.is_authenticated:
        return None
    return OrganizationMembership.objects.filter(
        user=user,
        organization_id=organization_id,
        status=OrganizationMembership.Status.ACTIVE,
        organization__status="active",
    ).select_related("organization").first()


def effective_permission_codes(membership):
    """Resolve permissions only through roles assigned inside this tenant."""
    if membership is None:
        return set()
    if membership.is_primary_admin:
        return set(PERMISSION_CATALOG)
    return set(
        RolePermission.objects.filter(
            role__organization_id=membership.organization_id,
            role__assignments__membership=membership,
        ).values_list("permission_id", flat=True).distinct()
    )


def has_permission(user, organization_id, permission_code):
    membership = active_membership(user, organization_id)
    return membership is not None and permission_code in effective_permission_codes(membership)


def can_access_branch(membership, branch):
    if membership is None or branch.organization_id != membership.organization_id:
        return False
    if membership.is_primary_admin:
        return True
    return membership.branch_access.filter(branch_id=branch.pk).exists()
