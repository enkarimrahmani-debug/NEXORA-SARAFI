from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django.utils.text import slugify
import uuid
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.branches.models import Branch, UserBranchAccess
from apps.organizations.models import Organization, OrganizationMembership
from apps.accounts.permissions import active_membership, effective_permission_codes, PERMISSION_CATALOG, has_permission, can_access_branch
from apps.accounts.models import Role, Permission, RolePermission
from apps.finance.services import record_audit_event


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


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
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

    if request.method == "GET":
        if not has_permission(request.user, organization_id, "branches.view"):
            return Response({"detail": "Branch view permission required."}, status=403)
    else:
        if not has_permission(request.user, organization_id, "branches.manage"):
            return Response({"detail": "Branch management permission required."}, status=403)
        name = request.data.get("name")
        code = request.data.get("code")
        if not isinstance(name, str) or not name.strip() or not isinstance(code, str) or not code.strip():
            return Response({"detail": "Non-empty branch name and code are required."}, status=400)
        if Branch.objects.filter(organization_id=organization_id, code=code.strip()).exists():
            return Response({"detail": "Branch code already exists in this organization."}, status=409)
        branch = Branch.objects.create(
            organization_id=organization_id, name=name.strip(), code=code.strip(),
            address=str(request.data.get("address", "")).strip(),
            phone=str(request.data.get("phone", "")).strip(),
        )
        record_audit_event(
            organization=membership.organization, branch=branch, actor=request.user,
            action="branch.created", entity_type="branch", entity_id=branch.id,
            payload={"name": branch.name, "code": branch.code},
        )
        return Response({
            "id": str(branch.id), "name": branch.name, "code": branch.code,
            "address": branch.address, "phone": branch.phone, "is_active": branch.is_active,
        }, status=201)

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


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def organization_members(request, organization_id):
    membership = active_membership(request.user, organization_id)
    if membership is None:
        return Response({"detail": "Organization access denied."}, status=403)
    if request.method == "GET":
        if not has_permission(request.user, organization_id, "staff.view"):
            return Response({"detail": "Staff view permission required."}, status=403)
        members = OrganizationMembership.objects.filter(
            organization_id=organization_id
        ).select_related("user").prefetch_related("assigned_roles", "branch_access")
        return Response({"members": [{
            "membership_id": str(item.id),
            "user_id": item.user_id,
            "username": item.user.get_username(),
            "email": item.user.email,
            "full_name": item.user.get_full_name(),
            "status": item.status,
            "is_primary_admin": item.is_primary_admin,
            "role_ids": [str(role.id) for role in item.assigned_roles.all()],
            "branch_ids": [str(access.branch_id) for access in item.branch_access.all()],
            "created_at": item.created_at,
        } for item in members.order_by("created_at")[:500]]})
    if not has_permission(request.user, organization_id, "staff.manage"):
        return Response({"detail": "Staff management permission required."}, status=403)
    user_id = request.data.get("user_id")
    User = get_user_model()
    user = User.objects.filter(pk=user_id, is_active=True).first() if user_id else None
    if user is None:
        return Response({"detail": "An existing user_id is required."}, status=400)
    if OrganizationMembership.objects.filter(organization_id=organization_id, user=user).exists():
        return Response({"detail": "This user already belongs to the organization."}, status=409)
    created = OrganizationMembership.objects.create(
        organization_id=organization_id, user=user,
        status=OrganizationMembership.Status.ACTIVE, is_primary_admin=False,
    )
    record_audit_event(
        organization=membership.organization, branch=None, actor=request.user,
        action="organization.member_added", entity_type="membership", entity_id=created.id,
        payload={"user_id": str(user.pk), "username": user.get_username()},
    )
    return Response({
        "membership_id": str(created.id), "user_id": user.pk,
        "username": user.get_username(), "status": created.status,
    }, status=201)


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def organization_member_status(request, organization_id, membership_id):
    actor_membership = active_membership(request.user, organization_id)
    if actor_membership is None or not has_permission(request.user, organization_id, "staff.manage"):
        return Response({"detail": "Staff management permission required."}, status=403)
    target = OrganizationMembership.objects.filter(
        id=membership_id, organization_id=organization_id
    ).select_related("user").first()
    if target is None:
        return Response({"detail": "Membership not found."}, status=404)
    if target.is_primary_admin:
        return Response({"detail": "Primary administrator status cannot be changed here."}, status=400)
    new_status = request.data.get("status")
    if new_status not in (OrganizationMembership.Status.ACTIVE, OrganizationMembership.Status.SUSPENDED):
        return Response({"detail": "status must be active or suspended."}, status=400)
    old_status = target.status
    target.status = new_status
    target.save(update_fields=["status"])
    record_audit_event(
        organization=actor_membership.organization, branch=None, actor=request.user,
        action="organization.member_status_changed", entity_type="membership", entity_id=target.id,
        payload={"user_id": str(target.user_id), "from_status": old_status, "to_status": new_status},
    )
    return Response({"membership_id": str(target.id), "status": target.status})


@api_view(["PATCH"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def organization_branch_detail(request, organization_id, branch_id):
    membership = active_membership(request.user, organization_id)
    if membership is None or not has_permission(request.user, organization_id, "branches.manage"):
        return Response({"detail": "Branch management permission required."}, status=403)
    branch = Branch.objects.filter(id=branch_id, organization_id=organization_id).first()
    if branch is None or not can_access_branch(membership, branch):
        return Response({"detail": "Branch not found."}, status=404)
    data = request.data
    for field in ("name", "code", "address", "phone"):
        if field in data:
            value = data[field]
            if not isinstance(value, str) or (field in ("name", "code") and not value.strip()):
                return Response({"detail": f"Invalid {field}."}, status=400)
            setattr(branch, field, value.strip())
    if "is_active" in data:
        if not isinstance(data["is_active"], bool):
            return Response({"detail": "is_active must be boolean."}, status=400)
        branch.is_active = data["is_active"]
    if Branch.objects.filter(organization_id=organization_id, code=branch.code).exclude(pk=branch.pk).exists():
        return Response({"detail": "Branch code already exists in this organization."}, status=409)
    branch.save()
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="branch.updated", entity_type="branch", entity_id=branch.id,
        payload={"name": branch.name, "code": branch.code, "is_active": branch.is_active},
    )
    return Response({
        "id": str(branch.id), "name": branch.name, "code": branch.code,
        "address": branch.address, "phone": branch.phone, "is_active": branch.is_active,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def create_organization(request):
    name = request.data.get("name")
    if not isinstance(name, str) or not name.strip():
        return Response({"detail": "Organization name is required."}, status=400)
    requested_slug = request.data.get("slug")
    slug = slugify(requested_slug if isinstance(requested_slug, str) and requested_slug.strip() else name)
    if not slug:
        slug = f"organization-{uuid.uuid4().hex[:8]}"
    if Organization.objects.filter(slug=slug).exists():
        return Response({"detail": "Organization slug already exists."}, status=409)
    branch_name = request.data.get("main_branch_name", "شعبه مرکزی")
    branch_code = request.data.get("main_branch_code", "MAIN")
    language = request.data.get("default_language", "fa")
    if not isinstance(branch_name, str) or not branch_name.strip() or not isinstance(branch_code, str) or not branch_code.strip():
        return Response({"detail": "Valid main branch name and code are required."}, status=400)
    if language not in ("fa", "ps", "en"):
        return Response({"detail": "default_language must be fa, ps, or en."}, status=400)
    if len(name.strip()) > 200 or len(slug) > 80 or len(branch_code.strip()) > 30:
        return Response({"detail": "Organization or branch field exceeds its maximum length."}, status=400)
    organization = Organization.objects.create(
        name=name.strip(), legal_name=str(request.data.get("legal_name", "")).strip(),
        slug=slug, status=Organization.Status.ACTIVE,
        default_language=language,
    )
    membership = OrganizationMembership.objects.create(
        organization=organization, user=request.user,
        status=OrganizationMembership.Status.ACTIVE, is_primary_admin=True,
    )
    branch = Branch.objects.create(
        organization=organization, name=branch_name.strip(), code=branch_code.strip(),
    )
    default_roles = {
        "branch-manager": (
            "مدیر شعبه",
            ["dashboard.view", "transactions.view", "transactions.create", "customers.view",
             "customers.manage", "rates.view", "cashboxes.view", "cashboxes.manage",
             "accounting.view", "reports.view", "branches.view"],
        ),
        "cashier": (
            "صندوق‌دار",
            ["dashboard.view", "transactions.view", "transactions.create", "customers.view",
             "rates.view", "cashboxes.view"],
        ),
        "accountant": (
            "حسابدار",
            ["dashboard.view", "transactions.view", "customers.view", "rates.view",
             "cashboxes.view", "accounting.view", "accounting.post", "reports.view"],
        ),
        "employee": (
            "کارمند",
            ["dashboard.view", "transactions.view", "customers.view"],
        ),
    }
    for role_code, (role_name, permission_codes) in default_roles.items():
        role = Role.objects.create(
            organization=organization, name=role_name, code=role_code, is_system=True,
        )
        for permission_code in permission_codes:
            permission, _ = Permission.objects.get_or_create(
                code=permission_code,
                defaults={"description": PERMISSION_CATALOG[permission_code]},
            )
            RolePermission.objects.create(role=role, permission=permission)
    record_audit_event(
        organization=organization, branch=branch, actor=request.user,
        action="organization.created", entity_type="organization", entity_id=organization.id,
        payload={"name": organization.name, "slug": organization.slug, "main_branch_id": str(branch.id)},
    )
    return Response({
        "organization_id": str(organization.id), "name": organization.name,
        "slug": organization.slug, "membership_id": str(membership.id),
        "main_branch": {"id": str(branch.id), "name": branch.name, "code": branch.code},
    }, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def available_organization_users(request, organization_id):
    membership = active_membership(request.user, organization_id)
    if membership is None or not has_permission(request.user, organization_id, "staff.manage"):
        return Response({"detail": "Staff management permission required."}, status=403)
    term = request.query_params.get("q", "").strip()
    if len(term) < 2:
        return Response({"users": []})
    User = get_user_model()
    existing_ids = OrganizationMembership.objects.filter(
        organization_id=organization_id
    ).values_list("user_id", flat=True)
    users = User.objects.filter(is_active=True).exclude(pk__in=existing_ids).filter(
        Q(username__icontains=term) | Q(email__icontains=term) |
        Q(first_name__icontains=term) | Q(last_name__icontains=term)
    ).order_by("username")[:20]
    return Response({"users": [{
        "id": user.pk, "username": user.get_username(),
        "email": user.email, "full_name": user.get_full_name(),
    } for user in users]})
