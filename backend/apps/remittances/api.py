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
from apps.remittances.models import Agent, AgentSettlement, Remittance
from apps.remittances.services import approve_remittance, pay_remittance, post_agent_settlement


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
            "payout_method": r.payout_method,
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
            payout_method = request.data.get("payout_method", Remittance.PayoutMethod.CASHBOX)
            payout_id = None
            if payout_method == Remittance.PayoutMethod.CASHBOX:
                payout_id = _uuid(request.data.get("payout_cashbox_id"))
                if payout_id is None:
                    return Response({"detail": "A valid payout_cashbox_id is required."}, status=400)
            elif payout_method != Remittance.PayoutMethod.AGENT:
                return Response({"detail": "Unsupported payout method."}, status=400)
            item, journal = pay_remittance(
                remittance_id=remittance_id, organization=membership.organization,
                user=request.user, payout_method=payout_method, payout_cashbox_id=payout_id,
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

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def agent_settlements_api(request, organization_id):
    permission = "agent_settlements.view" if request.method == "GET" else "agent_settlements.create"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Agent settlement access denied."}, status=403)
    if request.method == "GET":
        qs = AgentSettlement.objects.filter(organization_id=organization_id).select_related(
            "branch", "agent", "currency", "cashbox"
        )
        if not membership.is_primary_admin:
            qs = qs.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        return Response({"settlements": [{
            "id": str(item.pk), "reference": item.reference, "branch_id": str(item.branch_id),
            "branch": item.branch.name, "agent_id": str(item.agent_id), "agent": item.agent.name,
            "currency": item.currency_id, "amount": str(item.amount),
            "cashbox_id": str(item.cashbox_id), "cashbox": item.cashbox.name,
            "status": item.status, "note": item.note, "created_at": item.created_at,
            "approved_at": item.approved_at,
        } for item in qs[:250]]})

    data = request.data
    allowed = {"reference", "branch_id", "agent_id", "currency", "amount", "cashbox_id", "note"}
    if set(data.keys()) - allowed:
        return Response({"detail": "Unknown settlement fields."}, status=400)
    reference = data.get("reference")
    if not isinstance(reference, str) or not reference.strip() or len(reference.strip()) > 50:
        return Response({"detail": "A reference of at most 50 characters is required."}, status=400)
    if AgentSettlement.objects.filter(organization_id=organization_id, reference=reference.strip()).exists():
        return Response({"detail": "Settlement reference already exists."}, status=409)
    branch = _branch(membership, data.get("branch_id"))
    if branch is None:
        return Response({"detail": "Accessible settlement branch is required."}, status=403)
    agent_id = _uuid(data.get("agent_id"))
    agent = Agent.objects.filter(
        pk=agent_id, organization_id=organization_id, branch=branch, is_active=True
    ).first() if agent_id else None
    if agent is None:
        return Response({"detail": "Active agent not found in the selected branch."}, status=400)
    currency = Currency.objects.filter(code=str(data.get("currency", "")).upper(), is_active=True).first()
    if currency is None:
        return Response({"detail": "An active currency is required."}, status=400)
    cashbox_id = _uuid(data.get("cashbox_id"))
    cashbox = Cashbox.objects.filter(
        pk=cashbox_id, organization_id=organization_id, branch=branch,
        currency=currency, is_active=True,
    ).first() if cashbox_id else None
    if cashbox is None:
        return Response({"detail": "Active cashbox with matching branch and currency is required."}, status=400)
    try:
        amount = _amount(data.get("amount"))
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    quantum = Decimal("1").scaleb(-currency.decimal_places)
    if currency.decimal_places > 8 or amount != amount.quantize(quantum):
        return Response({"detail": "Amount exceeds currency decimal precision."}, status=400)
    note = data.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > 250:
        return Response({"detail": "note must be text of at most 250 characters."}, status=400)
    settlement = AgentSettlement.objects.create(
        organization=membership.organization, reference=reference.strip(),
        branch=branch, agent=agent, currency=currency, amount=amount,
        cashbox=cashbox, note=note.strip(), created_by=request.user,
    )
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="agent.settlement_created", entity_type="agent_settlement", entity_id=settlement.pk,
        payload={"reference": settlement.reference, "agent_id": str(agent.pk), "amount": str(amount), "currency": currency.pk},
    )
    return Response({"id": str(settlement.pk), "reference": settlement.reference, "status": settlement.status}, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def agent_settlement_action(request, organization_id, settlement_id):
    if request.data.get("action") != "approve":
        return Response({"detail": "Unsupported settlement action."}, status=400)
    membership = _membership(request, organization_id, "agent_settlements.approve")
    if membership is None or not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "Settlement approval and accounting.post permissions are required."}, status=403)
    settlement = AgentSettlement.objects.filter(
        pk=settlement_id, organization_id=organization_id
    ).select_related("branch").first()
    if settlement is None:
        return Response({"detail": "Agent settlement not found."}, status=404)
    if not can_access_branch(membership, settlement.branch):
        return Response({"detail": "Branch access denied."}, status=403)
    try:
        settlement, journal = post_agent_settlement(
            settlement_id=settlement_id, organization=membership.organization, user=request.user
        )
    except AgentSettlement.DoesNotExist:
        return Response({"detail": "Agent settlement not found."}, status=404)
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=409)
    return Response({
        "id": str(settlement.pk), "reference": settlement.reference,
        "status": settlement.status, "journal_id": str(journal.pk),
    })
