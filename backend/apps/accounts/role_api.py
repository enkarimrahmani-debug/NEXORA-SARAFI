from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.models import MembershipRole, Permission, Role, RolePermission
from apps.accounts.permissions import PERMISSION_CATALOG, active_membership, has_permission
from apps.organizations.models import OrganizationMembership
from apps.finance.services import record_audit_event


def _can_manage_roles(user, organization_id):
    return has_permission(user, organization_id, "roles.manage")


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def organization_roles(request, organization_id):
    """List or create roles inside an organization the user can administer."""
    membership = active_membership(request.user, organization_id)
    if membership is None:
        return Response({"detail": "Organization access denied."}, status=403)

    if request.method == "GET":
        roles = Role.objects.filter(organization_id=organization_id).prefetch_related("role_permissions__permission")
        return Response({"roles": [{
            "id": str(role.id),
            "name": role.name,
            "code": role.code,
            "is_system": role.is_system,
            "permissions": sorted(item.permission_id for item in role.role_permissions.all()),
        } for role in roles]})

    if not _can_manage_roles(request.user, organization_id):
        return Response({"detail": "Role management permission required."}, status=403)
    name = request.data.get("name")
    code = request.data.get("code")
    codes = request.data.get("permissions", [])
    if not isinstance(name, str) or not name.strip() or not isinstance(code, str) or not code.strip():
        return Response({"detail": "Non-empty name and code are required."}, status=400)
    if not isinstance(codes, list) or any(not isinstance(item, str) for item in codes):
        return Response({"detail": "permissions must be a list of permission codes."}, status=400)
    unknown = sorted(set(codes) - set(PERMISSION_CATALOG))
    if unknown:
        return Response({"detail": "Unknown permission codes.", "unknown": unknown}, status=400)
    if Role.objects.filter(organization_id=organization_id, code=code.strip()).exists():
        return Response({"detail": "A role with this code already exists."}, status=409)

    with transaction.atomic():
        role = Role.objects.create(organization_id=organization_id, name=name.strip(), code=code.strip())
        for permission_code in sorted(set(codes)):
            permission, _ = Permission.objects.get_or_create(
                code=permission_code,
                defaults={"description": PERMISSION_CATALOG[permission_code]},
            )
            RolePermission.objects.create(role=role, permission=permission)
    record_audit_event(
        organization=membership.organization, branch=None, actor=request.user,
        action="role.created", entity_type="role", entity_id=role.id,
        payload={"name": role.name, "code": role.code, "permissions": sorted(set(codes))},
    )
    return Response({
        "id": str(role.id), "name": role.name, "code": role.code,
        "permissions": sorted(set(codes)),
    }, status=201)


@api_view(["POST", "DELETE"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def assign_member_role(request, organization_id, membership_id):
    """Assign an organization-owned role to a membership in that same organization."""
    if not _can_manage_roles(request.user, organization_id):
        return Response({"detail": "Role management permission required."}, status=403)
    role_id = request.data.get("role_id")
    if not role_id:
        return Response({"detail": "role_id is required."}, status=400)
    target = OrganizationMembership.objects.filter(
        id=membership_id,
        organization_id=organization_id,
        status=OrganizationMembership.Status.ACTIVE,
    ).first()
    if target is None:
        return Response({"detail": "Active organization member not found."}, status=404)
    role = Role.objects.filter(id=role_id, organization_id=organization_id).first()
    if role is None:
        return Response({"detail": "Role not found in this organization."}, status=404)
    if request.method == "DELETE":
        deleted, _ = MembershipRole.objects.filter(membership=target, role=role).delete()
        if not deleted:
            return Response({"detail": "Role assignment not found."}, status=404)
        record_audit_event(
            organization=target.organization, branch=None, actor=request.user,
            action="role.unassigned", entity_type="membership", entity_id=target.id,
            payload={"role_id": str(role.id), "role_code": role.code},
        )
        return Response({"membership_id": str(target.id), "role_id": str(role.id), "removed": True})
    assignment, created = MembershipRole.objects.get_or_create(membership=target, role=role)
    if created:
        record_audit_event(
            organization=target.organization, branch=None, actor=request.user,
            action="role.assigned", entity_type="membership", entity_id=target.id,
            payload={"role_id": str(role.id), "role_code": role.code},
        )
    return Response({
        "membership_id": str(target.id),
        "role_id": str(role.id),
        "role_name": role.name,
        "created": created,
    }, status=201 if created else 200)
