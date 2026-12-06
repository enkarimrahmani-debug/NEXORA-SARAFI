from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.branches.models import Branch, UserBranchAccess
from apps.organizations.models import OrganizationMembership
from apps.accounts.permissions import active_membership, effective_permission_codes, PERMISSION_CATALOG


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_context(request):
    """Return only organizations and branches the signed-in user may access."""
    memberships = (
        OrganizationMembership.objects
        .filter(user=request.user, status=OrganizationMembership.Status.ACTIVE, organization__status="active")
        .select_related("organization")
        .prefetch_related("branch_access__branch")
    )
    organizations = []
    for membership in memberships:
        if membership.is_primary_admin:
            branches = Branch.objects.filter(
                organization_id=membership.organization_id,
                is_active=True,
            )
        else:
            branches = Branch.objects.filter(
                user_access__membership=membership,
                is_active=True,
                organization_id=membership.organization_id,
            )
        organizations.append({
            "id": str(membership.organization_id),
            "name": membership.organization.name,
            "slug": membership.organization.slug,
            "status": membership.organization.status,
            "is_primary_admin": membership.is_primary_admin,
            "branches": [
                {
                    "id": str(branch.id),
                    "name": branch.name,
                    "code": branch.code,
                    "address": branch.address,
                }
                for branch in branches.order_by("name")
            ],
        })
    return Response({"organizations": organizations})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def organization_branches(request, organization_id):
    """List active branches only after checking the user's organization membership."""
    membership = (
        OrganizationMembership.objects
        .filter(
            organization_id=organization_id,
            user=request.user,
            status=OrganizationMembership.Status.ACTIVE,
            organization__status="active",
        )
        .first()
    )
    if membership is None:
        return Response({"detail": "Organization access denied."}, status=403)

    branches = Branch.objects.filter(
        organization_id=organization_id,
        is_active=True,
    )
    if not membership.is_primary_admin:
        allowed_ids = UserBranchAccess.objects.filter(
            membership=membership,
            branch__organization_id=organization_id,
        ).values_list("branch_id", flat=True)
        branches = branches.filter(id__in=allowed_ids)

    return Response({
        "organization_id": str(organization_id),
        "branches": [
            {
                "id": str(branch.id),
                "name": branch.name,
                "code": branch.code,
                "address": branch.address,
                "phone": branch.phone,
                "is_active": branch.is_active,
            }
            for branch in branches.order_by("name")
        ],
    })



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_permissions(request):
    """Return the signed-in user's effective permissions for one organization."""
    organization_id = request.query_params.get("organization_id")
    if not organization_id:
        return Response({"detail": "organization_id is required."}, status=400)
    membership = active_membership(request.user, organization_id)
    if membership is None:
        return Response({"detail": "Organization access denied."}, status=403)
    codes = sorted(effective_permission_codes(membership))
    return Response({
        "organization_id": str(membership.organization_id),
        "is_primary_admin": membership.is_primary_admin,
        "permissions": codes,
        "catalog": [{"code": code, "description": description} for code, description in PERMISSION_CATALOG.items()],
    })
