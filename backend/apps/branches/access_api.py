from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import active_membership, has_permission
from apps.branches.models import Branch, UserBranchAccess
from apps.organizations.models import OrganizationMembership
from apps.finance.services import record_audit_event


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def member_branch_assignments(request, organization_id, membership_id):
    """Read or replace branch access for a member, constrained to one tenant."""
    actor_membership = active_membership(request.user, organization_id)
    if actor_membership is None:
        return Response({"detail": "Organization access denied."}, status=403)
    if not has_permission(request.user, organization_id, "staff.manage"):
        return Response({"detail": "Staff management permission required."}, status=403)

    target = OrganizationMembership.objects.filter(
        id=membership_id,
        organization_id=organization_id,
        status=OrganizationMembership.Status.ACTIVE,
    ).first()
    if target is None:
        return Response({"detail": "Active organization member not found."}, status=404)

    if request.method == "GET":
        ids = list(UserBranchAccess.objects.filter(membership=target).values_list("branch_id", flat=True))
        return Response({"membership_id": str(target.id), "branch_ids": [str(item) for item in ids]})

    branch_ids = request.data.get("branch_ids")
    if not isinstance(branch_ids, list):
        return Response({"detail": "branch_ids must be a list."}, status=400)
    normalized = {str(item) for item in branch_ids}
    branches = Branch.objects.filter(
        organization_id=organization_id,
        is_active=True,
        id__in=normalized,
    )
    found = {str(item) for item in branches.values_list("id", flat=True)}
    if found != normalized:
        return Response({"detail": "One or more branches are invalid or outside this organization."}, status=400)

    with transaction.atomic():
        UserBranchAccess.objects.filter(membership=target).exclude(branch_id__in=found).delete()
        existing = set(UserBranchAccess.objects.filter(membership=target).values_list("branch_id", flat=True))
        UserBranchAccess.objects.bulk_create([
            UserBranchAccess(membership=target, branch_id=branch_id)
            for branch_id in branches.values_list("id", flat=True)
            if branch_id not in existing
        ])
    record_audit_event(
        organization=actor_membership.organization, branch=None, actor=request.user,
        action="member.branch_access_replaced", entity_type="membership", entity_id=target.id,
        payload={"branch_ids": sorted(found)},
    )
    return Response({"membership_id": str(target.id), "branch_ids": sorted(found)})
