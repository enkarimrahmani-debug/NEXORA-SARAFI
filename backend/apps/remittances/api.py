import uuid
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Q
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import active_membership, can_access_branch, has_permission
from apps.branches.models import Branch
from apps.finance.models import Cashbox, Currency, Customer
from apps.finance.services import record_audit_event
from apps.remittances.models import Agent, Remittance
from apps.remittances.services import approve_remittance, pay_remittance


def _membership(request, organization_id, permission):
    membership = active_membership(request.user, organization_id)
    if membership is None or not has_permission(request.user, organization_id, permission):
        return None
    return membership


def _uuid(value):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _branch(membership, value):
    branch_id = _uuid(value)
    if branch_id is None:
        return None
    branch = Branch.objects.filter(
        pk=branch_id, organization_id=membership.organization_id, is_active=True
    ).first()
    return branch if branch and can_access_branch(membership, branch) else None


def _amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("amount must be a valid decimal number.")
    if not amount.is_finite() or amount <= 0 or amount.adjusted() >= 16:
        raise ValueError("amount must be a finite positive value within ledger limits.")
    return amount


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def agents_api(request, organization_id):
    permission = "agents.view" if request.method == "GET" else "agents.manage"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Agent access denied."}, status=403)
    if request.method == "GET":
        qs = Agent.objects.filter(organization_id=organization_id).select_related("branch")
        if not membership.is_primary_admin:
            qs = qs.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        return Response({"agents": [{
            "id": str(a.pk), "code": a.code, "name": a.name, "phone": a.phone,
            "address": a.address, "branch_id": str(a.branch_id),
            "branch_name": a.branch.name, "is_active": a.is_active,
        } for a in qs[:250]]})

    data = request.data
    allowed = {"branch_id", "code", "name", "phone", "address"}
    if set(data.keys()) - allowed:
        return Response({"detail": "Unknown agent fields."}, status=400)
    branch = _branch(membership, data.get("branch_id"))
    if branch is None:
        return Response({"detail": "Accessible branch is required."}, status=400)
    limits = {"code": 30, "name": 180}
    values = {}
    for field, limit in limits.items():
        value = data.get(field, "")
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            return Response({"detail": f"{field} is required and must be at most {limit} characters."}, status=400)
        values[field] = value.strip()
    for field in ("phone", "address"):
        value = data.get(field, "")
        if not isinstance(value, str) or (field == "phone" and len(value.strip()) > 40) or (field == "address" and len(value.strip()) > 2000):
            return Response({"detail": f"{field} must be text within its length limit."}, status=400)
        values[field] = value.strip()
    if Agent.objects.filter(organization_id=organization_id, code=values["code"]).exists():
        return Response({"detail": "Agent code already exists."}, status=409)
    agent = Agent.objects.create(organization=membership.organization, branch=branch, **values)
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="agent.created", entity_type="agent", entity_id=agent.pk,
        payload={"code": agent.code, "is_active": agent.is_active},
    )
    return Response({"id": str(agent.pk), "code": agent.code, "name": agent.name}, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def remittances_api(request, organization_id):
    permission = "remittances.view" if request.method == "GET" else "remittances.create"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Remittance access denied."}, status=403)

    if request.method == "GET":
        qs = Remittance.objects.filter(organization_id=organization_id).select_related(
            "origin_branch", "destination_branch", "agent", "customer", "currency"
        )
        if not membership.is_primary_admin:
            allowed = membership.branch_access.values_list("branch_id", flat=True)
            qs = qs.filter(Q(origin_branch_id__in=allowed) | Q(destination_branch_id__in=allowed))
        branch_id = request.query_params.get("branch_id")
        if branch_id:
            branch = _branch(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            qs = qs.filter(Q(origin_branch=branch) | Q(destination_branch=branch))
        return Response({"remittances": [{
            "id": str(r.pk), "reference": r.reference, "status": r.status,
            "origin_branch_id": str(r.origin_branch_id), "origin_branch": r.origin_branch.name,
            "destination_branch_id": str(r.destination_branch_id), "destination_branch": r.destination_branch.name,
            "agent_id": str(r.agent_id) if r.agent_id else None,
            "agent_name": r.agent.name if r.agent else "",
            "customer_id": str(r.customer_id) if r.customer_id else None,
            "sender_name": r.sender_name, "receiver_name": r.receiver_name,
            "receiver_phone": r.receiver_phone, "currency": r.currency_id,
            "amount": str(r.amount), "source_cashbox_id": str(r.source_cashbox_id),
            "payout_cashbox_id": str(r.payout_cashbox_id) if r.payout_cashbox_id else None,
            "note": r.note, "created_at": r.created_at,
            "approved_at": r.approved_at, "paid_at": r.paid_at,
        } for r in qs[:250]]})

    data = request.data
    allowed = {
        "reference", "origin_branch_id", "destination_branch_id", "agent_id",
        "customer_id", "sender_name", "receiver_name", "receiver_phone",
        "currency", "amount", "source_cashbox_id", "note",
    }
    unknown = sorted(set(data.keys()) - allowed)
    if unknown:
        return Response({"detail": "Unknown remittance fields.", "fields": unknown}, status=400)
    for field in ("reference", "sender_name", "receiver_name"):
        value = data.get(field)
        limit = {"reference": 50, "sender_name": 180, "receiver_name": 180}[field]
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            return Response({"detail": f"{field} is required and must be at most {limit} characters."}, status=400)
    reference = data["reference"].strip()
    if Remittance.objects.filter(organization_id=organization_id, reference=reference).exists():
        return Response({"detail": "Remittance reference already exists."}, status=409)
    origin = _branch(membership, data.get("origin_branch_id"))
    destination = _branch(membership, data.get("destination_branch_id"))
    if origin is None or destination is None:
        return Response({"detail": "Both origin and destination branches must be accessible."}, status=403)
    source_id = _uuid(data.get("source_cashbox_id"))
    source = Cashbox.objects.select_for_update().filter(
        pk=source_id, organization_id=organization_id, branch=origin, is_active=True
    ).select_related("currency").first() if source_id else None
    if source is None:
        return Response({"detail": "Active source cashbox not found in origin branch."}, status=400)
    currency = Currency.objects.filter(code=str(data.get("currency", "")).upper(), is_active=True).first()
    if currency is None or source.currency_id != currency.pk:
        return Response({"detail": "Currency must match the active source cashbox."}, status=400)
    try:
        amount = _amount(data.get("amount"))
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    quantum = Decimal("1").scaleb(-currency.decimal_places)
    if currency.decimal_places > 8 or amount != amount.quantize(quantum):
        return Response({"detail": "Amount exceeds currency decimal precision."}, status=400)

    agent = None
    if data.get("agent_id"):
        agent_id = _uuid(data.get("agent_id"))
        agent = Agent.objects.filter(
            pk=agent_id, organization_id=organization_id, branch=destination, is_active=True
        ).first() if agent_id else None
        if agent is None:
            return Response({"detail": "Active agent not found in destination branch."}, status=400)
    customer = None
    if data.get("customer_id"):
        customer_id = _uuid(data.get("customer_id"))
        customer = Customer.objects.filter(pk=customer_id, organization_id=organization_id).first() if customer_id else None
        if customer is None:
            return Response({"detail": "Customer not found in this organization."}, status=404)
    phone = data.get("receiver_phone", "")
    note = data.get("note", "")
    if not isinstance(phone, str) or len(phone.strip()) > 40 or not isinstance(note, str) or len(note.strip()) > 250:
        return Response({"detail": "receiver_phone or note has an invalid value."}, status=400)

    item = Remittance.objects.create(
        organization=membership.organization, reference=reference,
        origin_branch=origin, destination_branch=destination, agent=agent,
        customer=customer, sender_name=data["sender_name"].strip(),
        receiver_name=data["receiver_name"].strip(), receiver_phone=phone.strip(),
        currency=currency, amount=amount, source_cashbox=source,
        note=note.strip(), status=Remittance.Status.PENDING, created_by=request.user,
    )
    record_audit_event(
        organization=membership.organization, branch=origin, actor=request.user,
        action="remittance.created", entity_type="remittance", entity_id=item.pk,
        payload={"reference": item.reference, "amount": str(item.amount), "currency": currency.pk, "destination_branch_id": str(destination.pk)},
    )
    return Response({"id": str(item.pk), "reference": item.reference, "status": item.status}, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def remittance_action(request, organization_id, remittance_id):
    action = request.data.get("action")
    permission = {
        "approve": "remittances.approve",
        "pay": "remittances.pay",
    }.get(action)
    if permission is None:
        return Response({"detail": "Unsupported remittance action."}, status=400)
    membership = _membership(request, organization_id, permission)
    if membership is None or not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "Remittance action and accounting.post permissions are required."}, status=403)
    item = Remittance.objects.filter(pk=remittance_id, organization_id=organization_id).select_related(
        "origin_branch", "destination_branch"
    ).first()
    if item is None:
        return Response({"detail": "Remittance not found."}, status=404)
    target_branch = item.origin_branch if action == "approve" else item.destination_branch
    if not can_access_branch(membership, target_branch):
        return Response({"detail": "Branch access denied."}, status=403)
    try:
        if action == "approve":
            item, journal = approve_remittance(
                remittance_id=remittance_id, organization=membership.organization, user=request.user
            )
        else:
            payout_id = _uuid(request.data.get("payout_cashbox_id"))
            if payout_id is None:
                return Response({"detail": "A valid payout_cashbox_id is required."}, status=400)
            item, journal = pay_remittance(
                remittance_id=remittance_id, organization=membership.organization,
                user=request.user, payout_cashbox_id=payout_id,
            )
    except Remittance.DoesNotExist:
        return Response({"detail": "Remittance not found."}, status=404)
    except Cashbox.DoesNotExist:
        return Response({"detail": "Payout cashbox not found."}, status=404)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=409)
    return Response({
        "id": str(item.pk), "reference": item.reference, "status": item.status,
        "journal_id": str(journal.pk),
    })
