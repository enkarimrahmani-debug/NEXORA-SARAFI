import uuid
import re
from decimal import Decimal, InvalidOperation
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from django.db.models import Q, Sum, Case, When, Value, IntegerField
from django.db import transaction
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.permissions import active_membership, can_access_branch, has_permission
from apps.branches.models import Branch
from apps.finance.models import Currency, ExchangeRate, Customer, BankAccount, Cashbox, ExchangeTransaction, LedgerEntry, LedgerJournal, CashCountSession, CashboxShift, CashVoucher
from apps.finance.services import post_exchange_transaction, reverse_exchange_transaction, post_journal, record_audit_event


def _membership(request, organization_id, permission):
    membership = active_membership(request.user, organization_id)
    if membership is None or not has_permission(request.user, organization_id, permission):
        return None
    return membership


def _decimal(value, field):
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{field} must be a valid number.")
    if not result.is_finite() or result <= 0:
        raise ValueError(f"{field} must be greater than zero.")
    return result


def _uuid_or_none(value):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError):
        return None


def _mask_account_number(value):
    if len(value) <= 4:
        return "*" * len(value)
    return "*" * (len(value) - 4) + value[-4:]


def _branch_for(membership, branch_id):
    normalized_id = _uuid_or_none(branch_id)
    if normalized_id is None:
        return None
    branch = Branch.objects.filter(
        id=normalized_id, organization_id=membership.organization_id, is_active=True
    ).first()
    if branch is None or not can_access_branch(membership, branch):
        return None
    return branch


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def customers_api(request, organization_id):
    permission = "customers.view" if request.method == "GET" else "customers.manage"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Customer access denied."}, status=403)
    if request.method == "GET":
        qs = Customer.objects.filter(organization_id=organization_id)
        term = request.query_params.get("q", "").strip()
        if term:
            from django.db.models import Q
            qs = qs.filter(Q(full_name__icontains=term) | Q(phone__icontains=term) | Q(customer_no__icontains=term))
        return Response({"customers": [{
            "id": str(c.id), "customer_no": c.customer_no, "full_name": c.full_name,
            "phone": c.phone, "national_id": c.national_id, "address": c.address,
            "status": c.status, "created_at": c.created_at,
        } for c in qs[:250]]})
    data = request.data
    field_limits = {"customer_no": 40, "full_name": 180, "phone": 40, "national_id": 80}
    allowed = set(field_limits) | {"address"}
    unknown = sorted(set(data.keys()) - allowed)
    if unknown:
        return Response({"detail": "Unknown customer fields.", "fields": unknown}, status=400)
    required = ("customer_no", "full_name")
    if any(not isinstance(data.get(key), str) or not data.get(key).strip() for key in required):
        return Response({"detail": "customer_no and full_name are required."}, status=400)
    normalized = {}
    for field in allowed:
        value = data.get(field, "")
        if not isinstance(value, str):
            return Response({"detail": f"{field} must be text."}, status=400)
        value = value.strip()
        if field in field_limits and len(value) > field_limits[field]:
            return Response({"detail": f"{field} exceeds {field_limits[field]} characters."}, status=400)
        normalized[field] = value
    if Customer.objects.filter(organization_id=organization_id, customer_no=normalized["customer_no"]).exists():
        return Response({"detail": "Customer number already exists."}, status=409)
    customer = Customer.objects.create(
        organization_id=organization_id, customer_no=normalized["customer_no"],
        full_name=normalized["full_name"], phone=normalized["phone"],
        national_id=normalized["national_id"], address=normalized["address"],
    )
    record_audit_event(
        organization=membership.organization, branch=None, actor=request.user,
        action="customer.created", entity_type="customer", entity_id=customer.id,
        payload={"customer_no": customer.customer_no, "status": customer.status},
    )
    return Response({"id": str(customer.id), "customer_no": customer.customer_no, "full_name": customer.full_name}, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def exchange_rates_api(request, organization_id):
    permission = "rates.view" if request.method == "GET" else "rates.manage"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Exchange-rate access denied."}, status=403)
    if request.method == "GET":
        qs = ExchangeRate.objects.filter(organization_id=organization_id, is_active=True).select_related("branch", "base_currency", "quote_currency")
        branch_id = request.query_params.get("branch_id")
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            qs = qs.filter(Q(branch=branch) | Q(branch__isnull=True))
        elif not membership.is_primary_admin:
            allowed = membership.branch_access.values_list("branch_id", flat=True)
            qs = qs.filter(branch__isnull=True) | qs.filter(branch_id__in=allowed)
        return Response({"rates": [{
            "id": str(r.id), "branch_id": str(r.branch_id) if r.branch_id else None,
            "base_currency": r.base_currency_id, "quote_currency": r.quote_currency_id,
            "buy_rate": str(r.buy_rate), "sell_rate": str(r.sell_rate),
            "effective_at": r.effective_at,
        } for r in qs.order_by("-effective_at")[:250]]})
    data = request.data
    branch = None
    if data.get("branch_id"):
        branch = _branch_for(membership, data["branch_id"])
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
    base = Currency.objects.filter(code=str(data.get("base_currency", "")).upper(), is_active=True).first()
    quote = Currency.objects.filter(code=str(data.get("quote_currency", "")).upper(), is_active=True).first()
    if not base or not quote or base.pk == quote.pk:
        return Response({"detail": "Two different active currencies are required."}, status=400)
    effective_at = parse_datetime(str(data.get("effective_at", "")))
    if effective_at is None or timezone.is_naive(effective_at):
        return Response({"detail": "effective_at must be an ISO datetime with a timezone offset."}, status=400)
    try:
        buy = _decimal(data.get("buy_rate"), "buy_rate")
        sell = _decimal(data.get("sell_rate"), "sell_rate")
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    rate = ExchangeRate.objects.create(
        organization_id=organization_id, branch=branch, base_currency=base, quote_currency=quote,
        buy_rate=buy, sell_rate=sell, effective_at=effective_at, created_by=request.user,
    )
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="exchange_rate.created", entity_type="exchange_rate", entity_id=rate.id,
        payload={"base_currency": base.pk, "quote_currency": quote.pk, "buy_rate": str(buy), "sell_rate": str(sell)},
    )
    return Response({"id": str(rate.id), "buy_rate": str(rate.buy_rate), "sell_rate": str(rate.sell_rate)}, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashboxes_api(request, organization_id):
    permission = "cashboxes.view" if request.method == "GET" else "cashboxes.manage"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Cashbox access denied."}, status=403)
    if request.method == "GET":
        qs = Cashbox.objects.filter(organization_id=organization_id).select_related("branch", "currency")
        if not membership.is_primary_admin:
            qs = qs.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id")
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            qs = qs.filter(branch=branch)
        return Response({"cashboxes": [{
            "id": str(c.id), "branch_id": str(c.branch_id), "branch_name": c.branch.name,
            "code": c.code, "name": c.name, "currency": c.currency_id, "is_active": c.is_active,
        } for c in qs]})
    data = request.data
    branch = _branch_for(membership, data.get("branch_id"))
    currency = Currency.objects.filter(code=str(data.get("currency", "")).upper(), is_active=True).first()
    code, name = data.get("code"), data.get("name")
    if branch is None or currency is None or not isinstance(code, str) or not code.strip() or not isinstance(name, str) or not name.strip():
        return Response({"detail": "Accessible branch, active currency, code and name are required."}, status=400)
    if Cashbox.objects.filter(organization_id=organization_id, code=code.strip()).exists():
        return Response({"detail": "Cashbox code already exists."}, status=409)
    opening_balance = None
    if data.get("opening_balance") not in (None, ""):
        try:
            raw_opening = Decimal(str(data.get("opening_balance")))
            if not raw_opening.is_finite() or raw_opening < 0:
                raise ValueError("opening_balance cannot be negative.")
            if raw_opening > 0:
                opening_balance = raw_opening
        except (InvalidOperation, ValueError) as exc:
            return Response({"detail": str(exc) or "Invalid opening balance."}, status=400)
        quantum = Decimal("1").scaleb(-currency.decimal_places)
        if opening_balance is not None and opening_balance != opening_balance.quantize(quantum):
            return Response({"detail": "Opening balance exceeds currency decimal precision."}, status=400)
    if opening_balance is not None and not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "accounting.post permission is required to record an opening balance."}, status=403)
    cashbox = Cashbox.objects.create(organization_id=organization_id, branch=branch, currency=currency, code=code.strip(), name=name.strip())
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="cashbox.created", entity_type="cashbox", entity_id=cashbox.id,
        payload={"code": cashbox.code, "currency": currency.pk},
    )
    opening_journal = None
    if opening_balance is not None:
        opening_journal = post_journal(
            organization=membership.organization, branch=branch,
            reference=f"OPEN-{cashbox.code}",
            description=f"Opening balance for cashbox {cashbox.code}",
            created_by=request.user,
            lines=[
                {"account_code": f"CASHBOX:{cashbox.id}", "currency": currency, "debit": opening_balance, "credit": 0},
                {"account_code": "OPENING_BALANCE", "currency": currency, "debit": 0, "credit": opening_balance},
            ],
        )
        record_audit_event(
            organization=membership.organization, branch=branch, actor=request.user,
            action="cashbox.opening_balance_recorded", entity_type="cashbox", entity_id=cashbox.id,
            payload={"journal_id": str(opening_journal.id), "amount": str(opening_balance), "currency": currency.pk},
        )
    return Response({
        "id": str(cashbox.id), "code": cashbox.code, "name": cashbox.name,
        "opening_balance": str(opening_balance) if opening_balance is not None else None,
    }, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def exchange_transactions_api(request, organization_id):
    permission = "transactions.view" if request.method == "GET" else "transactions.create"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Transaction access denied."}, status=403)
    if request.method == "GET":
        qs = ExchangeTransaction.objects.filter(organization_id=organization_id).select_related("branch", "customer", "from_currency", "to_currency")
        if not membership.is_primary_admin:
            qs = qs.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id")
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            qs = qs.filter(branch=branch)
        return Response({"transactions": [{
            "id": str(t.id), "reference": t.reference, "kind": t.kind, "status": t.status,
            "branch_id": str(t.branch_id), "customer_id": str(t.customer_id) if t.customer_id else None,
            "customer_name": t.customer.full_name if t.customer else "",
            "from_currency": t.from_currency_id, "to_currency": t.to_currency_id,
            "from_amount": str(t.from_amount), "rate": str(t.rate), "to_amount": str(t.to_amount),
            "from_cashbox_id": str(t.from_cashbox_id) if t.from_cashbox_id else None,
            "to_cashbox_id": str(t.to_cashbox_id) if t.to_cashbox_id else None,
            "created_at": t.created_at,
        } for t in qs[:250]]})
    data = request.data
    allowed_fields = {
        "branch_id", "reference", "kind", "from_currency", "to_currency",
        "customer_id", "from_cashbox_id", "to_cashbox_id",
        "from_amount", "rate", "to_amount",
    }
    unknown_fields = sorted(set(data.keys()) - allowed_fields)
    if unknown_fields:
        return Response({"detail": "Unknown transaction fields.", "fields": unknown_fields}, status=400)
    branch = _branch_for(membership, data.get("branch_id"))
    kind = data.get("kind")
    if branch is None or not isinstance(kind, str) or kind not in ExchangeTransaction.Kind.values:
        return Response({"detail": "Accessible branch and valid transaction kind are required."}, status=400)
    from_currency = Currency.objects.filter(code=str(data.get("from_currency", "")).upper(), is_active=True).first()
    to_currency = Currency.objects.filter(code=str(data.get("to_currency", "")).upper(), is_active=True).first()
    if not from_currency or not to_currency or from_currency.pk == to_currency.pk:
        return Response({"detail": "Two different active currencies are required."}, status=400)
    customer = None
    if data.get("customer_id"):
        customer_id = _uuid_or_none(data.get("customer_id"))
        if customer_id is None:
            return Response({"detail": "Customer not found in this organization."}, status=404)
        customer = Customer.objects.filter(id=customer_id, organization_id=organization_id, status=Customer.Status.ACTIVE).first()
        if customer is None:
            return Response({"detail": "Customer not found in this organization."}, status=404)
    from_cashbox_id = _uuid_or_none(data.get("from_cashbox_id"))
    to_cashbox_id = _uuid_or_none(data.get("to_cashbox_id"))
    if from_cashbox_id is None or to_cashbox_id is None:
        return Response({"detail": "Different active source and destination cashboxes matching the currencies are required."}, status=400)
    from_cashbox = Cashbox.objects.filter(id=from_cashbox_id, organization_id=organization_id, branch=branch, currency=from_currency, is_active=True).first()
    to_cashbox = Cashbox.objects.filter(id=to_cashbox_id, organization_id=organization_id, branch=branch, currency=to_currency, is_active=True).first()
    if from_cashbox is None or to_cashbox is None or from_cashbox.pk == to_cashbox.pk:
        return Response({"detail": "Different active source and destination cashboxes matching the currencies are required."}, status=400)
    raw_reference = data.get("reference", "")
    if not isinstance(raw_reference, str):
        return Response({"detail": "reference must be text."}, status=400)
    reference = raw_reference.strip()
    if not reference or len(reference) > 50:
        return Response({"detail": "reference is required and must not exceed 50 characters."}, status=400)
    if ExchangeTransaction.objects.filter(organization_id=organization_id, reference=reference).exists():
        return Response({"detail": "Transaction reference already exists."}, status=409)
    try:
        from_amount = _decimal(data.get("from_amount"), "from_amount")
        rate = _decimal(data.get("rate"), "rate")
        if data.get("to_amount") in (None, ""):
            to_quantum = Decimal("1").scaleb(-to_currency.decimal_places)
            to_amount = (from_amount * rate).quantize(to_quantum)
        else:
            to_amount = _decimal(data.get("to_amount"), "to_amount")
    except (ValueError, InvalidOperation) as exc:
        return Response({"detail": str(exc) or "Invalid amount."}, status=400)
    rate_scope = ExchangeRate.objects.filter(
        organization_id=organization_id, is_active=True, effective_at__lte=timezone.now(),
    ).filter(Q(branch=branch) | Q(branch__isnull=True))
    configured_rate = rate_scope.filter(
        base_currency=from_currency, quote_currency=to_currency,
    ).annotate(branch_priority=Case(When(branch=branch, then=Value(0)), default=Value(1), output_field=IntegerField())).order_by("branch_priority", "-effective_at", "-created_at").first()
    inverse_rate = False
    if configured_rate is None:
        configured_rate = rate_scope.filter(
            base_currency=to_currency, quote_currency=from_currency,
        ).annotate(branch_priority=Case(When(branch=branch, then=Value(0)), default=Value(1), output_field=IntegerField())).order_by("branch_priority", "-effective_at", "-created_at").first()
        inverse_rate = configured_rate is not None
    rate_override = False
    if configured_rate is None:
        if not has_permission(request.user, organization_id, "rates.manage"):
            return Response({"detail": "No active exchange rate is configured for this currency pair."}, status=400)
        rate_override = True
    else:
        if inverse_rate:
            rate_quantum = Decimal("1").scaleb(-10)
            buy_value = (Decimal("1") / configured_rate.sell_rate).quantize(rate_quantum)
            sell_value = (Decimal("1") / configured_rate.buy_rate).quantize(rate_quantum)
        else:
            buy_value = configured_rate.buy_rate
            sell_value = configured_rate.sell_rate
        permitted_rates = (
            [buy_value] if kind == ExchangeTransaction.Kind.BUY
            else [sell_value] if kind == ExchangeTransaction.Kind.SELL
            else [buy_value, sell_value]
        )
        if rate not in permitted_rates:
            if not has_permission(request.user, organization_id, "rates.manage"):
                return Response({"detail": "Transaction rate does not match the active organization or branch rate."}, status=400)
            rate_override = True
    from_quantum = Decimal("1").scaleb(-from_currency.decimal_places)
    to_quantum = Decimal("1").scaleb(-to_currency.decimal_places)
    if to_amount <= 0:
        return Response({"detail": "The calculated destination amount is too small for the destination currency precision."}, status=400)
    if from_amount != from_amount.quantize(from_quantum):
        return Response({"detail": "from_amount has more decimal places than the source currency allows."}, status=400)
    expected_to_amount = (from_amount * rate).quantize(to_quantum)
    if to_amount != expected_to_amount:
        return Response({"detail": f"to_amount must equal the source amount multiplied by rate and rounded to {to_currency.decimal_places} decimal places."}, status=400)
    txn = ExchangeTransaction.objects.create(
        organization_id=organization_id, branch=branch, reference=reference, kind=kind,
        customer=customer, from_cashbox=from_cashbox, to_cashbox=to_cashbox,
        from_currency=from_currency, to_currency=to_currency,
        from_amount=from_amount, rate=rate, to_amount=to_amount,
        created_by=request.user, status=ExchangeTransaction.Status.DRAFT,
    )
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="exchange_transaction.created", entity_type="exchange_transaction",
        entity_id=txn.id,
        payload={
            "reference": txn.reference, "kind": txn.kind,
            "from_amount": str(txn.from_amount), "from_currency": txn.from_currency_id,
            "to_amount": str(txn.to_amount), "to_currency": txn.to_currency_id,
            "rate": str(txn.rate), "status": txn.status,
            "rate_override": rate_override,
        },
    )
    return Response({
        "id": str(txn.id), "reference": txn.reference, "status": txn.status,
        "rate_override": rate_override,
    }, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def accounting_balances_api(request, organization_id):
    """Derive balances from posted ledger entries; never trust cached cashbox totals."""
    membership = _membership(request, organization_id, "accounting.view")
    if membership is None:
        return Response({"detail": "Accounting access denied."}, status=403)
    from django.db.models import Sum

    entries = LedgerEntry.objects.filter(
        journal__organization_id=organization_id,
        journal__status=LedgerJournal.Status.POSTED,
    ).select_related("currency", "journal", "branch")
    if not membership.is_primary_admin:
        allowed = membership.branch_access.values_list("branch_id", flat=True)
        entries = entries.filter(branch_id__in=allowed)
    branch_id = request.query_params.get("branch_id")
    if branch_id:
        branch = _branch_for(membership, branch_id)
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
        entries = entries.filter(branch=branch)
    grouped = entries.values("account_code", "currency_id").annotate(
        debit_total=Sum("debit"), credit_total=Sum("credit")
    ).order_by("account_code", "currency_id")
    return Response({"balances": [{
        "account_code": item["account_code"],
        "currency": item["currency_id"],
        "debit": str(item["debit_total"] or 0),
        "credit": str(item["credit_total"] or 0),
        "net_debit": str((item["debit_total"] or 0) - (item["credit_total"] or 0)),
    } for item in grouped]})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def accounting_journals_api(request, organization_id):
    """Read-only, branch-scoped view of posted journal documents."""
    membership = _membership(request, organization_id, "accounting.view")
    if membership is None:
        return Response({"detail": "Accounting access denied."}, status=403)

    from django.utils.dateparse import parse_date

    from_date_raw = request.query_params.get("from_date", "").strip()
    to_date_raw = request.query_params.get("to_date", "").strip()
    from_date = parse_date(from_date_raw) if from_date_raw else None
    to_date = parse_date(to_date_raw) if to_date_raw else None
    if (from_date_raw and from_date is None) or (to_date_raw and to_date is None):
        return Response({"detail": "Dates must use YYYY-MM-DD format."}, status=400)
    if from_date and to_date and from_date > to_date:
        return Response({"detail": "from_date cannot be after to_date."}, status=400)

    try:
        page = int(request.query_params.get("page", "1"))
        page_size = int(request.query_params.get("page_size", "50"))
        if page < 1 or page_size < 1:
            raise ValueError
        page_size = min(page_size, 100)
    except (TypeError, ValueError):
        return Response({"detail": "page and page_size must be positive integers."}, status=400)

    journals = LedgerJournal.objects.filter(
        organization_id=organization_id,
        status=LedgerJournal.Status.POSTED,
    ).select_related("branch", "created_by").prefetch_related("entries__currency")
    if not membership.is_primary_admin:
        allowed = membership.branch_access.values_list("branch_id", flat=True)
        journals = journals.filter(branch_id__in=allowed)

    branch_id = request.query_params.get("branch_id", "").strip()
    if branch_id:
        branch = _branch_for(membership, branch_id)
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
        journals = journals.filter(branch=branch)
    if from_date:
        journals = journals.filter(created_at__date__gte=from_date)
    if to_date:
        journals = journals.filter(created_at__date__lte=to_date)

    term = request.query_params.get("q", "").strip()[:80]
    if term:
        journals = journals.filter(
            Q(reference__icontains=term)
            | Q(description__icontains=term)
            | Q(entries__account_code__icontains=term)
        ).distinct()

    journals = journals.order_by("-created_at", "-id")
    total = journals.count()
    start = (page - 1) * page_size
    selected = list(journals[start:start + page_size])
    return Response({
        "journals": [{
            "id": str(journal.pk),
            "reference": journal.reference,
            "description": journal.description,
            "branch_id": str(journal.branch_id),
            "branch": journal.branch.name,
            "status": journal.status,
            "created_at": journal.created_at,
            "posted_at": journal.posted_at,
            "created_by": journal.created_by.get_username() if journal.created_by else None,
            "entries": [{
                "account_code": entry.account_code,
                "currency": entry.currency_id,
                "debit": str(entry.debit),
                "credit": str(entry.credit),
                "memo": entry.memo,
            } for entry in journal.entries.all()],
        } for journal in selected],
        "pagination": {
            "page": page,
            "page_size": page_size,
            "total": total,
            "has_more": start + len(selected) < total,
        },
    })



@api_view(["POST"])
@permission_classes([IsAuthenticated])
def exchange_transaction_action(request, organization_id, transaction_id):
    action = str(request.data.get("action", "")).lower()
    permission = "accounting.post" if action == "post" else "transactions.reverse" if action == "reverse" else None
    if permission is None:
        return Response({"detail": "action must be post or reverse."}, status=400)
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Transaction action denied."}, status=403)
    from apps.finance.models import ExchangeTransaction
    txn = ExchangeTransaction.objects.filter(id=transaction_id, organization_id=organization_id).select_related("branch").first()
    if txn is None or not can_access_branch(membership, txn.branch):
        return Response({"detail": "Transaction not found."}, status=404)
    try:
        if action == "post":
            updated, journal = post_exchange_transaction(
                transaction_id=transaction_id, organization=membership.organization, user=request.user
            )
        else:
            updated, journal = reverse_exchange_transaction(
                transaction_id=transaction_id, organization=membership.organization,
                user=request.user, reason=str(request.data.get("reason", "")).strip(),
            )
    except (ValueError, ExchangeTransaction.DoesNotExist, LedgerJournal.DoesNotExist) as exc:
        return Response({"detail": str(exc)}, status=400)
    return Response({
        "transaction_id": str(updated.id), "status": updated.status,
        "journal_id": str(journal.id), "journal_reference": journal.reference,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def cashbox_balances_api(request, organization_id):
    membership = _membership(request, organization_id, "cashboxes.view")
    if membership is None:
        return Response({"detail": "Cashbox access denied."}, status=403)
    cashboxes = Cashbox.objects.filter(organization_id=organization_id, is_active=True).select_related("currency", "branch")
    if not membership.is_primary_admin:
        cashboxes = cashboxes.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
    branch_id = request.query_params.get("branch_id")
    if branch_id:
        branch = _branch_for(membership, branch_id)
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
        cashboxes = cashboxes.filter(branch=branch)
    result = []
    for box in cashboxes:
        entries = LedgerEntry.objects.filter(
            journal__organization_id=organization_id,
            journal__status=LedgerJournal.Status.POSTED,
            account_code=f"CASHBOX:{box.id}",
            currency_id=box.currency_id,
        )
        totals = entries.aggregate(debit=Sum("debit"), credit=Sum("credit"))
        debit = totals["debit"] or Decimal("0")
        credit = totals["credit"] or Decimal("0")
        result.append({
            "cashbox_id": str(box.id), "code": box.code, "name": box.name,
            "branch_id": str(box.branch_id), "currency": box.currency_id,
            "debit": str(debit), "credit": str(credit), "balance": format(debit - credit, ".8f"),
        })
    return Response({"cashboxes": result})



@api_view(["GET"])
@permission_classes([IsAuthenticated])
def audit_events_api(request, organization_id):
    membership = _membership(request, organization_id, "reports.view")
    if membership is None:
        return Response({"detail": "Audit access denied."}, status=403)
    from apps.finance.models import AuditEvent
    from apps.finance.services import verify_audit_chain
    valid, invalid_event_id = verify_audit_chain(membership.organization)
    events = AuditEvent.objects.filter(organization_id=organization_id).select_related("branch", "actor")
    if not membership.is_primary_admin:
        events = events.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
    branch_id = request.query_params.get("branch_id", "").strip()
    if branch_id:
        branch = _branch_for(membership, branch_id)
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
        events = events.filter(branch=branch)
    action_filter = request.query_params.get("action", "").strip()
    entity_filter = request.query_params.get("entity_type", "").strip()
    if action_filter:
        events = events.filter(action=action_filter[:80])
    if entity_filter:
        events = events.filter(entity_type=entity_filter[:80])
    before_sequence = request.query_params.get("before_sequence")
    if before_sequence:
        try:
            cursor = int(before_sequence)
            if cursor <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"detail": "before_sequence must be a positive integer."}, status=400)
        events = events.filter(sequence__lt=cursor)
    try:
        page_size = int(request.query_params.get("limit", "50"))
        if page_size < 1:
            raise ValueError
    except (TypeError, ValueError):
        return Response({"detail": "limit must be a positive integer."}, status=400)
    page_size = min(page_size, 200)
    page = list(events.order_by("-sequence")[:page_size + 1])
    has_more = len(page) > page_size
    page = page[:page_size]
    next_cursor = page[-1].sequence if has_more and page else None
    return Response({
        "integrity": {"valid": valid, "first_invalid_event_id": invalid_event_id},
        "pagination": {"limit": page_size, "has_more": has_more, "next_before_sequence": next_cursor},
        "events": [{
            "id": str(event.id), "sequence": event.sequence, "branch_id": str(event.branch_id) if event.branch_id else None,
            "actor": event.actor.get_username() if event.actor else None,
            "action": event.action, "entity_type": event.entity_type,
            "entity_id": event.entity_id, "payload": event.payload,
            "previous_hash": event.previous_hash, "event_hash": event.event_hash,
            "created_at": event.created_at,
        } for event in page],
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cashbox_opening_balance_api(request, organization_id, cashbox_id):
    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "Opening balance permission denied."}, status=403)
    try:
        amount = _decimal(request.data.get("amount"), "amount")
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    with transaction.atomic():
        box = Cashbox.objects.select_for_update().filter(
            id=cashbox_id, organization_id=organization_id, is_active=True, branch__is_active=True
        ).select_related("branch", "currency").first()
        if box is None or not can_access_branch(membership, box.branch):
            return Response({"detail": "Cashbox not found."}, status=404)
        quantum = Decimal("1").scaleb(-box.currency.decimal_places)
        if amount != amount.quantize(quantum):
            return Response({"detail": "Amount exceeds the currency decimal precision."}, status=400)
        account_code = f"CASHBOX:{box.id}"
        if LedgerEntry.objects.filter(
            journal__organization_id=organization_id,
            account_code=account_code,
            currency=box.currency,
        ).exists():
            return Response({"detail": "Opening balance has already been recorded for this cashbox."}, status=409)
        journal = post_journal(
            organization=membership.organization, branch=box.branch,
            reference=f"OPEN-{box.code}",
            description=f"Opening balance for cashbox {box.code}",
            created_by=request.user,
            lines=[
                {"account_code": account_code, "currency": box.currency, "debit": amount, "credit": 0, "memo": "Cashbox opening balance"},
                {"account_code": "OPENING_BALANCE", "currency": box.currency, "debit": 0, "credit": amount, "memo": "Opening balance offset"},
            ],
        )
        record_audit_event(
            organization=membership.organization, branch=box.branch, actor=request.user,
            action="cashbox.opening_balance_recorded", entity_type="cashbox",
            entity_id=box.id, payload={"journal_id": str(journal.id), "amount": str(amount), "currency": box.currency_id},
        )
    return Response({"cashbox_id": str(box.id), "journal_id": str(journal.id), "opening_balance": str(amount)}, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def currencies_api(request):
    currencies = Currency.objects.filter(is_active=True).order_by("code")
    return Response({"currencies": [{
        "code": currency.code, "name": currency.name,
        "symbol": currency.symbol, "decimal_places": currency.decimal_places,
    } for currency in currencies]})


@api_view(["GET", "PATCH"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def customer_detail_api(request, organization_id, customer_id):
    permission = "customers.view" if request.method == "GET" else "customers.manage"
    membership = _membership(request, organization_id, permission)
    if membership is None:
        return Response({"detail": "Customer access denied."}, status=403)
    customer = Customer.objects.select_for_update().filter(
        id=customer_id, organization_id=organization_id
    ).first()
    if customer is None:
        return Response({"detail": "Customer not found."}, status=404)
    if request.method == "GET":
        return Response({
            "id": str(customer.id), "customer_no": customer.customer_no,
            "full_name": customer.full_name, "phone": customer.phone,
            "national_id": customer.national_id, "address": customer.address,
            "status": customer.status, "created_at": customer.created_at,
        })

    field_limits = {
        "customer_no": 40, "full_name": 180, "phone": 40,
        "national_id": 80,
    }
    text_fields = set(field_limits) | {"address"}
    allowed = text_fields | {"status"}
    unknown = sorted(set(request.data.keys()) - allowed)
    if unknown:
        return Response({"detail": "Unknown customer fields.", "fields": unknown}, status=400)
    if not request.data:
        return Response({"detail": "At least one field is required."}, status=400)

    changed_fields = []
    for field, value in request.data.items():
        if field in text_fields:
            if not isinstance(value, str):
                return Response({"detail": f"{field} must be text."}, status=400)
            value = value.strip()
            if field in ("customer_no", "full_name") and not value:
                return Response({"detail": f"{field} cannot be empty."}, status=400)
            if field in field_limits and len(value) > field_limits[field]:
                return Response({"detail": f"{field} exceeds {field_limits[field]} characters."}, status=400)
        elif field == "status" and value not in Customer.Status.values:
            return Response({"detail": "Invalid customer status."}, status=400)
        if getattr(customer, field) != value:
            setattr(customer, field, value)
            changed_fields.append(field)

    if not changed_fields:
        return Response({
            "id": str(customer.id), "customer_no": customer.customer_no,
            "full_name": customer.full_name, "status": customer.status,
            "changed": False,
        })

    if Customer.objects.filter(
        organization_id=organization_id, customer_no=customer.customer_no
    ).exclude(pk=customer.pk).exists():
        return Response({"detail": "Customer number already exists."}, status=409)

    customer.save(update_fields=changed_fields)
    record_audit_event(
        organization=membership.organization, branch=None, actor=request.user,
        action="customer.updated", entity_type="customer", entity_id=customer.id,
        payload={
            "customer_no": customer.customer_no,
            "status": customer.status,
            "changed_fields": sorted(changed_fields),
        },
    )
    return Response({
        "id": str(customer.id), "customer_no": customer.customer_no,
        "full_name": customer.full_name, "status": customer.status,
        "changed": True,
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def transaction_summary_api(request, organization_id):
    membership = _membership(request, organization_id, "reports.view")
    if membership is None:
        return Response({"detail": "Report access denied."}, status=403)
    from django.db.models import Count
    from django.utils.dateparse import parse_date
    qs = ExchangeTransaction.objects.filter(organization_id=organization_id)
    if not membership.is_primary_admin:
        qs = qs.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
    branch_id = request.query_params.get("branch_id")
    if branch_id:
        branch = _branch_for(membership, branch_id)
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
        qs = qs.filter(branch=branch)
    start_text = request.query_params.get("from_date")
    end_text = request.query_params.get("to_date")
    start_date = parse_date(start_text) if start_text else None
    end_date = parse_date(end_text) if end_text else None
    if start_text and start_date is None:
        return Response({"detail": "from_date must use YYYY-MM-DD."}, status=400)
    if end_text and end_date is None:
        return Response({"detail": "to_date must use YYYY-MM-DD."}, status=400)
    if start_date and end_date and start_date > end_date:
        return Response({"detail": "from_date cannot be after to_date."}, status=400)
    if start_date:
        qs = qs.filter(created_at__date__gte=start_date)
    if end_date:
        qs = qs.filter(created_at__date__lte=end_date)
    groups = qs.values("kind", "status", "from_currency_id", "to_currency_id").annotate(
        count=Count("id"), total_from=Sum("from_amount"), total_to=Sum("to_amount")
    ).order_by("kind", "status", "from_currency_id", "to_currency_id")
    return Response({
        "summary": [{
            "kind": item["kind"], "status": item["status"],
            "from_currency": item["from_currency_id"], "to_currency": item["to_currency_id"],
            "count": item["count"], "total_from": str(item["total_from"] or 0),
            "total_to": str(item["total_to"] or 0),
        } for item in groups],
        "filters": {"branch_id": branch_id, "from_date": start_text, "to_date": end_text},
    })


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_api(request, organization_id):
    membership = _membership(request, organization_id, "dashboard.view")
    if membership is None:
        return Response({"detail": "Dashboard access denied."}, status=403)
    from django.utils import timezone
    from django.db.models import Count
    from django.db.models.functions import TruncDate
    from datetime import timedelta
    today = timezone.localdate()
    transactions = ExchangeTransaction.objects.filter(organization_id=organization_id)
    cashboxes = Cashbox.objects.filter(organization_id=organization_id, is_active=True)
    customers = Customer.objects.filter(organization_id=organization_id, status=Customer.Status.ACTIVE)
    rates = ExchangeRate.objects.filter(organization_id=organization_id, is_active=True)
    if not membership.is_primary_admin:
        allowed = membership.branch_access.values_list("branch_id", flat=True)
        transactions = transactions.filter(branch_id__in=allowed)
        cashboxes = cashboxes.filter(branch_id__in=allowed)
        rates = rates.filter(Q(branch__isnull=True) | Q(branch_id__in=allowed))
    branch_id = request.query_params.get("branch_id")
    if branch_id:
        branch = _branch_for(membership, branch_id)
        if branch is None:
            return Response({"detail": "Branch access denied."}, status=403)
        transactions = transactions.filter(branch=branch)
        cashboxes = cashboxes.filter(branch=branch)
        rates = rates.filter(Q(branch__isnull=True) | Q(branch=branch))
        customers = customers  # Customers are organization-wide.
    recent = transactions.select_related("from_currency", "to_currency", "branch", "customer").order_by("-created_at")[:10]
    summary = transactions.aggregate(
        total=Count("id"),
        posted=Count("id", filter=Q(status=ExchangeTransaction.Status.POSTED)),
        drafts=Count("id", filter=Q(status=ExchangeTransaction.Status.DRAFT)),
        today=Count("id", filter=Q(created_at__date=today)),
    )
    trend_start = today - timedelta(days=6)
    daily_counts = {
        item["day"]: item["count"]
        for item in transactions.filter(created_at__date__gte=trend_start, created_at__date__lte=today)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    }
    daily_activity = [
        {"date": trend_start + timedelta(days=offset),
         "count": daily_counts.get(trend_start + timedelta(days=offset), 0)}
        for offset in range(7)
    ]
    latest_rates = rates.select_related("base_currency", "quote_currency").order_by("-effective_at")[:8]
    cashbox_balance_rows = []
    for box in cashboxes.select_related("branch", "currency").order_by("branch__name", "name"):
        totals = LedgerEntry.objects.filter(
            journal__organization_id=organization_id,
            journal__status=LedgerJournal.Status.POSTED,
            account_code=f"CASHBOX:{box.id}",
            currency_id=box.currency_id,
        ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
        debit = totals["debit"] or Decimal("0")
        credit = totals["credit"] or Decimal("0")
        cashbox_balance_rows.append({
            "cashbox_id": str(box.id), "code": box.code, "name": box.name,
            "branch": box.branch.name, "branch_id": str(box.branch_id),
            "currency": box.currency_id, "balance": format(debit - credit, ".8f"),
        })
    return Response({
        "daily_activity": daily_activity,
        "summary": {
            "transactions_total": summary["total"],
            "transactions_posted": summary["posted"],
            "transactions_draft": summary["drafts"],
            "transactions_today": summary["today"],
            "active_customers": customers.count(),
            "active_cashboxes": cashboxes.count(),
        },
        "recent_transactions": [{
            "id": str(item.id), "reference": item.reference, "kind": item.kind,
            "status": item.status, "branch": item.branch.name,
            "customer_name": item.customer.full_name if item.customer else "",
            "from_amount": str(item.from_amount), "from_currency": item.from_currency_id,
            "to_amount": str(item.to_amount), "to_currency": item.to_currency_id,
            "created_at": item.created_at,
        } for item in recent],
        "latest_rates": [{
            "id": str(item.id), "branch_id": str(item.branch_id) if item.branch_id else None,
            "base_currency": item.base_currency_id, "quote_currency": item.quote_currency_id,
            "buy_rate": str(item.buy_rate), "sell_rate": str(item.sell_rate),
            "effective_at": item.effective_at,
        } for item in latest_rates],
        "cashbox_balances": cashbox_balance_rows,
    })



@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashbox_internal_transfer_api(request, organization_id):
    """Move same-currency funds between two cashboxes in one branch."""
    membership = _membership(request, organization_id, "cashboxes.manage")
    if membership is None or not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "Cashbox management and accounting.post permissions are required."}, status=403)

    data = request.data
    allowed = {"from_cashbox_id", "to_cashbox_id", "amount", "description"}
    if set(data.keys()) - allowed:
        return Response({"detail": "Unknown transfer fields."}, status=400)
    from_id = _uuid_or_none(data.get("from_cashbox_id"))
    to_id = _uuid_or_none(data.get("to_cashbox_id"))
    if from_id is None or to_id is None or from_id == to_id:
        return Response({"detail": "Two different valid cashbox identifiers are required."}, status=400)
    try:
        amount = _decimal(data.get("amount"), "amount")
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)

    boxes = list(
        Cashbox.objects.select_for_update()
        .select_related("branch", "currency")
        .filter(organization_id=organization_id, id__in=[from_id, to_id])
        .order_by("id")
    )
    by_id = {box.id: box for box in boxes}
    source, destination = by_id.get(from_id), by_id.get(to_id)
    if source is None or destination is None:
        return Response({"detail": "Cashbox not found in this organization."}, status=404)
    if not can_access_branch(membership, source.branch) or not can_access_branch(membership, destination.branch):
        return Response({"detail": "Branch access denied."}, status=403)
    if not source.is_active or not destination.is_active or not source.branch.is_active:
        return Response({"detail": "Both cashboxes and their branch must be active."}, status=400)
    if source.branch_id != destination.branch_id:
        return Response({"detail": "Internal transfer is limited to cashboxes in the same branch."}, status=400)
    if source.currency_id != destination.currency_id:
        return Response({"detail": "Cashboxes must use the same currency."}, status=400)

    if source.currency.decimal_places > 8 or amount.adjusted() >= 16:
        return Response({"detail": "Amount exceeds supported ledger precision."}, status=400)
    quantum = Decimal("1").scaleb(-source.currency.decimal_places)
    if amount != amount.quantize(quantum):
        return Response({"detail": "Amount exceeds currency decimal precision."}, status=400)

    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id,
        journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{source.id}",
        currency_id=source.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    available = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if available < amount:
        return Response({"detail": "Insufficient source cashbox balance."}, status=409)

    reference = f"CB-TRANSFER-{uuid.uuid4().hex[:16].upper()}"
    description = data.get("description", "")
    if not isinstance(description, str) or len(description.strip()) > 250:
        return Response({"detail": "description must be text of at most 250 characters."}, status=400)
    journal = post_journal(
        organization=membership.organization,
        branch=source.branch,
        reference=reference,
        description=description.strip() or f"Internal cashbox transfer {reference}",
        created_by=request.user,
        lines=[
            {"account_code": f"CASHBOX:{destination.id}", "currency": source.currency, "debit": amount, "credit": 0, "memo": f"Transfer received from {source.code}"},
            {"account_code": f"CASHBOX:{source.id}", "currency": source.currency, "debit": 0, "credit": amount, "memo": f"Transfer sent to {destination.code}"},
        ],
    )
    record_audit_event(
        organization=membership.organization, branch=source.branch, actor=request.user,
        action="cashbox.internal_transfer", entity_type="ledger_journal", entity_id=journal.id,
        payload={
            "reference": reference, "from_cashbox": str(source.id),
            "to_cashbox": str(destination.id), "amount": str(amount),
            "currency": source.currency_id,
        },
    )
    return Response({
        "journal_id": str(journal.id), "reference": reference,
        "from_cashbox_id": str(source.id), "to_cashbox_id": str(destination.id),
        "amount": str(amount), "currency": source.currency_id, "status": journal.status,
    }, status=201)



@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def bank_accounts_api(request, organization_id):
    """List and register organization bank accounts with branch isolation."""
    if request.method == "GET":
        membership = _membership(request, organization_id, "accounting.view")
        if membership is None:
            return Response({"detail": "Bank account access denied."}, status=403)
        accounts = BankAccount.objects.filter(organization_id=organization_id).select_related("branch", "currency")
        if not membership.is_primary_admin:
            accounts = accounts.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id", "").strip()
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            accounts = accounts.filter(branch=branch)
        rows = []
        for account in accounts[:250]:
            totals = LedgerEntry.objects.filter(
                journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
                account_code=f"BANK:{account.id}", currency_id=account.currency_id,
            ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
            balance = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
            rows.append({
                "id": str(account.id), "code": account.code, "bank_name": account.bank_name,
                "account_name": account.account_name,
                "account_number_masked": _mask_account_number(account.account_number),
                "branch_id": str(account.branch_id), "branch": account.branch.name,
                "currency": account.currency_id, "balance": format(balance, ".8f"),
                "is_active": account.is_active,
            })
        return Response({"bank_accounts": rows})

    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "accounting.post permission is required."}, status=403)
    data = request.data
    allowed = {"code", "bank_name", "account_name", "account_number", "branch_id", "currency"}
    if set(data.keys()) - allowed:
        return Response({"detail": "Unknown bank account fields."}, status=400)
    values = {}
    for field, limit in (("code", 30), ("bank_name", 120), ("account_name", 160), ("account_number", 80)):
        value = data.get(field)
        if not isinstance(value, str) or not value.strip() or len(value.strip()) > limit:
            return Response({"detail": f"{field} is required text of at most {limit} characters."}, status=400)
        values[field] = value.strip()
    if not values["code"].replace("-", "").replace("_", "").isalnum():
        return Response({"detail": "Bank account code may contain only letters, numbers, hyphens and underscores."}, status=400)
    branch = _branch_for(membership, data.get("branch_id"))
    if branch is None:
        return Response({"detail": "Branch access denied."}, status=403)
    currency = Currency.objects.filter(pk=data.get("currency"), is_active=True).first()
    if currency is None:
        return Response({"detail": "Active currency not found."}, status=400)
    if BankAccount.objects.filter(organization_id=organization_id, code__iexact=values["code"]).exists():
        return Response({"detail": "Bank account code already exists."}, status=409)
    if BankAccount.objects.filter(organization_id=organization_id, bank_name__iexact=values["bank_name"], account_number=values["account_number"]).exists():
        return Response({"detail": "This bank account is already registered."}, status=409)
    account = BankAccount.objects.create(
        organization=membership.organization, branch=branch, currency=currency, **values
    )
    record_audit_event(
        organization=membership.organization, branch=branch, actor=request.user,
        action="bank_account.created", entity_type="bank_account", entity_id=account.id,
        payload={"code": account.code, "bank_name": account.bank_name, "currency": currency.code},
    )
    return Response({
        "id": str(account.id), "code": account.code, "bank_name": account.bank_name,
        "account_name": account.account_name, "account_number_masked": _mask_account_number(account.account_number),
        "branch_id": str(branch.id), "branch": branch.name, "currency": currency.code,
        "balance": "0.00000000", "is_active": account.is_active,
    }, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def bank_transfer_api(request, organization_id):
    """Transfer funds between a bank account and a same-branch cashbox."""
    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "accounting.post permission is required."}, status=403)
    data = request.data
    allowed = {"bank_account_id", "cashbox_id", "direction", "amount", "description"}
    if set(data.keys()) - allowed:
        return Response({"detail": "Unknown bank transfer fields."}, status=400)
    bank_id, cashbox_id = _uuid_or_none(data.get("bank_account_id")), _uuid_or_none(data.get("cashbox_id"))
    direction = data.get("direction")
    if bank_id is None or cashbox_id is None or direction not in ("deposit", "withdrawal"):
        return Response({"detail": "Valid bank account, cashbox and direction are required."}, status=400)
    try:
        amount = _decimal(data.get("amount"), "amount")
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    bank = BankAccount.objects.select_for_update().select_related("branch", "currency").filter(
        organization_id=organization_id, pk=bank_id
    ).first()
    cashbox = Cashbox.objects.select_for_update().select_related("branch", "currency").filter(
        organization_id=organization_id, pk=cashbox_id
    ).first()
    if bank is None or cashbox is None:
        return Response({"detail": "Bank account or cashbox not found in this organization."}, status=404)
    if not can_access_branch(membership, bank.branch) or not can_access_branch(membership, cashbox.branch):
        return Response({"detail": "Branch access denied."}, status=403)
    if not bank.is_active or not cashbox.is_active or not bank.branch.is_active:
        return Response({"detail": "Bank account, cashbox and branch must be active."}, status=400)
    if bank.branch_id != cashbox.branch_id or bank.currency_id != cashbox.currency_id:
        return Response({"detail": "Bank account and cashbox must share the same branch and currency."}, status=400)
    if bank.currency.decimal_places > 8 or amount.adjusted() >= 16:
        return Response({"detail": "Amount exceeds supported ledger precision."}, status=400)
    quantum = Decimal("1").scaleb(-bank.currency.decimal_places)
    if amount != amount.quantize(quantum):
        return Response({"detail": "Amount exceeds currency decimal precision."}, status=400)
    source_code = f"CASHBOX:{cashbox.id}" if direction == "deposit" else f"BANK:{bank.id}"
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=source_code, currency_id=bank.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    available = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if available < amount:
        return Response({"detail": "Insufficient source balance."}, status=409)
    description = data.get("description", "")
    if not isinstance(description, str) or len(description.strip()) > 250:
        return Response({"detail": "description must be text of at most 250 characters."}, status=400)
    reference = f"BANK-{uuid.uuid4().hex[:16].upper()}"
    if direction == "deposit":
        lines = [
            {"account_code": f"BANK:{bank.id}", "currency": bank.currency, "debit": amount, "credit": 0, "memo": "Deposit to bank"},
            {"account_code": f"CASHBOX:{cashbox.id}", "currency": bank.currency, "debit": 0, "credit": amount, "memo": "Cash deposited to bank"},
        ]
    else:
        lines = [
            {"account_code": f"CASHBOX:{cashbox.id}", "currency": bank.currency, "debit": amount, "credit": 0, "memo": "Cash withdrawn from bank"},
            {"account_code": f"BANK:{bank.id}", "currency": bank.currency, "debit": 0, "credit": amount, "memo": "Bank withdrawal"},
        ]
    journal = post_journal(
        organization=membership.organization, branch=bank.branch, reference=reference,
        description=description.strip() or f"Bank {direction}: {bank.code}",
        created_by=request.user, lines=lines,
    )
    record_audit_event(
        organization=membership.organization, branch=bank.branch, actor=request.user,
        action=f"bank.{direction}", entity_type="ledger_journal", entity_id=journal.id,
        payload={"reference": reference, "bank_account_id": str(bank.id), "cashbox_id": str(cashbox.id),
                 "amount": str(amount), "currency": bank.currency_id},
    )
    return Response({"journal_id": str(journal.id), "reference": reference, "direction": direction,
                     "bank_account_id": str(bank.id), "cashbox_id": str(cashbox.id),
                     "amount": str(amount), "currency": bank.currency_id, "status": journal.status}, status=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashbox_counts_api(request, organization_id):
    """Create immutable physical counts and list branch-scoped count sessions."""
    if request.method == "GET":
        membership = _membership(request, organization_id, "cashboxes.view")
        if membership is None:
            return Response({"detail": "Cashbox access denied."}, status=403)
        sessions = CashCountSession.objects.filter(organization_id=organization_id).select_related(
            "branch", "cashbox", "cashbox__currency", "counted_by", "approved_by"
        )
        if not membership.is_primary_admin:
            sessions = sessions.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id", "").strip()
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            sessions = sessions.filter(branch=branch)
        return Response({"counts": [{
            "id": str(item.id), "reference": item.reference, "cashbox_id": str(item.cashbox_id),
            "cashbox": item.cashbox.name, "branch_id": str(item.branch_id), "branch": item.branch.name,
            "currency": item.cashbox.currency_id, "book_balance": str(item.book_balance),
            "counted_balance": str(item.counted_balance), "difference": str(item.difference),
            "status": item.status, "note": item.note, "counted_by": item.counted_by.get_username(),
            "approved_by": item.approved_by.get_username() if item.approved_by else None,
            "created_at": item.created_at, "approved_at": item.approved_at,
            "journal_id": str(item.journal_id) if item.journal_id else None,
        } for item in sessions[:250]]})

    membership = _membership(request, organization_id, "cashboxes.manage")
    if membership is None or not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "Cashbox management and accounting.post permissions are required."}, status=403)
    data = request.data
    if set(data.keys()) - {"cashbox_id", "counted_balance", "note"}:
        return Response({"detail": "Unknown cash count fields."}, status=400)
    cashbox_id = _uuid_or_none(data.get("cashbox_id"))
    if cashbox_id is None:
        return Response({"detail": "A valid cashbox_id is required."}, status=400)
    try:
        counted = Decimal(str(data.get("counted_balance")))
    except (InvalidOperation, TypeError, ValueError):
        return Response({"detail": "counted_balance must be a valid number."}, status=400)
    if not counted.is_finite() or counted < 0 or counted.adjusted() >= 16:
        return Response({"detail": "counted_balance must be a non-negative supported amount."}, status=400)
    note = data.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > 250:
        return Response({"detail": "note must be text of at most 250 characters."}, status=400)

    box = Cashbox.objects.select_for_update().select_related("branch", "currency").filter(
        id=cashbox_id, organization_id=organization_id, is_active=True, branch__is_active=True
    ).first()
    if box is None:
        return Response({"detail": "Cashbox not found."}, status=404)
    if not can_access_branch(membership, box.branch):
        return Response({"detail": "Branch access denied."}, status=403)
    quantum = Decimal("1").scaleb(-box.currency.decimal_places)
    if counted != counted.quantize(quantum):
        return Response({"detail": "Counted amount exceeds currency decimal precision."}, status=400)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{box.id}", currency_id=box.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    book = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    difference = counted - book
    reference = f"COUNT-{uuid.uuid4().hex[:16].upper()}"
    session = CashCountSession.objects.create(
        organization=membership.organization, branch=box.branch, cashbox=box,
        reference=reference, book_balance=book, counted_balance=counted,
        difference=difference, note=note.strip(), counted_by=request.user,
    )
    record_audit_event(
        organization=membership.organization, branch=box.branch, actor=request.user,
        action="cashbox.count.created", entity_type="cash_count", entity_id=session.id,
        payload={"reference": reference, "cashbox_id": str(box.id), "book_balance": str(book),
                 "counted_balance": str(counted), "difference": str(difference), "currency": box.currency_id},
    )
    return Response({
        "id": str(session.id), "reference": reference, "book_balance": str(book),
        "counted_balance": str(counted), "difference": str(difference),
        "currency": box.currency_id, "status": session.status,
    }, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashbox_count_action(request, organization_id, count_id):
    if set(request.data.keys()) != {"action"} or request.data.get("action") != "approve":
        return Response({"detail": "Only the approve action is supported."}, status=400)
    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "Cash count approval permission denied."}, status=403)
    session = CashCountSession.objects.select_for_update().select_related(
        "branch", "cashbox", "cashbox__currency", "counted_by"
    ).filter(pk=count_id, organization_id=organization_id).first()
    if session is None or not can_access_branch(membership, session.branch):
        return Response({"detail": "Cash count not found."}, status=404)
    if session.status != CashCountSession.Status.PENDING:
        return Response({"detail": "Only pending cash counts can be approved."}, status=409)
    if session.counted_by_id == request.user.id:
        return Response({"detail": "The person who counted the cash cannot approve the same count."}, status=403)
    box = Cashbox.objects.select_for_update().select_related("currency").filter(
        pk=session.cashbox_id, organization_id=organization_id, is_active=True
    ).first()
    if box is None or not box.branch.is_active:
        return Response({"detail": "Cashbox is no longer active."}, status=409)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{box.id}", currency_id=box.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    current_book = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if current_book != session.book_balance:
        return Response({"detail": "Cashbox ledger changed after the count. Create a new physical count."}, status=409)

    journal = None
    difference = session.difference
    if difference > 0:
        lines = [
            {"account_code": f"CASHBOX:{box.id}", "currency": box.currency, "debit": difference, "credit": 0, "memo": "Physical cash count overage"},
            {"account_code": "CASH_OVERAGE", "currency": box.currency, "debit": 0, "credit": difference, "memo": "Cash count overage"},
        ]
    elif difference < 0:
        shortage = abs(difference)
        lines = [
            {"account_code": "CASH_SHORTAGE", "currency": box.currency, "debit": shortage, "credit": 0, "memo": "Physical cash count shortage"},
            {"account_code": f"CASHBOX:{box.id}", "currency": box.currency, "debit": 0, "credit": shortage, "memo": "Physical cash count shortage"},
        ]
    else:
        lines = []
    if lines:
        journal = post_journal(
            organization=membership.organization, branch=session.branch,
            reference=f"COUNT-ADJ-{session.reference[-16:]}",
            description=f"Physical cash count adjustment {session.reference}",
            created_by=request.user, lines=lines,
        )
    approved_at = timezone.now()
    changed = CashCountSession.objects.filter(
        pk=session.pk, status=CashCountSession.Status.PENDING
    ).update(
        status=CashCountSession.Status.APPROVED, approved_by=request.user,
        approved_at=approved_at, journal=journal,
    )
    if changed != 1:
        return Response({"detail": "Cash count state changed before approval."}, status=409)
    record_audit_event(
        organization=membership.organization, branch=session.branch, actor=request.user,
        action="cashbox.count.approved", entity_type="cash_count", entity_id=session.id,
        payload={"reference": session.reference, "cashbox_id": str(box.id),
                 "difference": str(difference), "currency": box.currency_id,
                 "journal_id": str(journal.id) if journal else None},
    )
    return Response({
        "id": str(session.id), "status": CashCountSession.Status.APPROVED,
        "difference": str(difference), "journal_id": str(journal.id) if journal else None,
    })


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashbox_shifts_api(request, organization_id):
    if request.method == "GET":
        membership = _membership(request, organization_id, "cashboxes.view")
        if membership is None:
            return Response({"detail": "Cashbox access denied."}, status=403)
        shifts = CashboxShift.objects.filter(organization_id=organization_id).select_related(
            "branch", "cashbox", "cashbox__currency", "opened_by", "close_requested_by", "approved_by"
        )
        if not membership.is_primary_admin:
            shifts = shifts.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id", "").strip()
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            shifts = shifts.filter(branch=branch)
        return Response({"shifts": [{
            "id": str(item.id), "reference": item.reference, "status": item.status,
            "cashbox_id": str(item.cashbox_id), "cashbox": item.cashbox.name,
            "branch_id": str(item.branch_id), "branch": item.branch.name,
            "currency": item.cashbox.currency_id, "opening_balance": str(item.opening_balance),
            "expected_closing_balance": str(item.expected_closing_balance) if item.expected_closing_balance is not None else None,
            "counted_balance": str(item.counted_balance) if item.counted_balance is not None else None,
            "difference": str(item.difference) if item.difference is not None else None,
            "opened_by": item.opened_by.get_username(),
            "close_requested_by": item.close_requested_by.get_username() if item.close_requested_by else None,
            "approved_by": item.approved_by.get_username() if item.approved_by else None,
            "opened_at": item.opened_at, "close_requested_at": item.close_requested_at,
            "closed_at": item.closed_at, "journal_id": str(item.journal_id) if item.journal_id else None,
            "note": item.note, "close_note": item.close_note,
        } for item in shifts[:250]]})

    membership = _membership(request, organization_id, "cashboxes.manage")
    if membership is None or not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "Cashbox management and accounting.post permissions are required."}, status=403)
    if set(request.data.keys()) - {"cashbox_id", "note"}:
        return Response({"detail": "Unknown shift fields."}, status=400)
    cashbox_id = _uuid_or_none(request.data.get("cashbox_id"))
    note = request.data.get("note", "")
    if cashbox_id is None:
        return Response({"detail": "A valid cashbox_id is required."}, status=400)
    if not isinstance(note, str) or len(note.strip()) > 250:
        return Response({"detail": "note must be text of at most 250 characters."}, status=400)
    box = Cashbox.objects.select_for_update().select_related("branch", "currency").filter(
        pk=cashbox_id, organization_id=organization_id, is_active=True, branch__is_active=True
    ).first()
    if box is None or not can_access_branch(membership, box.branch):
        return Response({"detail": "Cashbox not found."}, status=404)
    if CashboxShift.objects.filter(
        cashbox=box, status__in=[CashboxShift.Status.OPEN, CashboxShift.Status.PENDING_APPROVAL]
    ).exists():
        return Response({"detail": "This cashbox already has an open or awaiting-approval shift."}, status=409)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{box.id}", currency_id=box.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    opening = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    shift = CashboxShift.objects.create(
        organization=membership.organization, branch=box.branch, cashbox=box,
        reference=f"SHIFT-{uuid.uuid4().hex[:16].upper()}",
        opening_balance=opening, opened_by=request.user, note=note.strip(),
    )
    record_audit_event(
        organization=membership.organization, branch=box.branch, actor=request.user,
        action="cashbox.shift.opened", entity_type="cashbox_shift", entity_id=shift.id,
        payload={"reference": shift.reference, "cashbox_id": str(box.id), "opening_balance": str(opening), "currency": box.currency_id},
    )
    return Response({
        "id": str(shift.id), "reference": shift.reference, "status": shift.status,
        "opening_balance": str(opening), "currency": box.currency_id,
    }, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashbox_shift_close(request, organization_id, shift_id):
    membership = _membership(request, organization_id, "cashboxes.manage")
    if membership is None or not has_permission(request.user, organization_id, "accounting.post"):
        return Response({"detail": "Cashbox management and accounting.post permissions are required."}, status=403)
    if set(request.data.keys()) - {"counted_balance", "note"}:
        return Response({"detail": "Unknown shift closing fields."}, status=400)
    try:
        counted = Decimal(str(request.data.get("counted_balance")))
    except (InvalidOperation, TypeError, ValueError):
        return Response({"detail": "counted_balance must be a valid number."}, status=400)
    if not counted.is_finite() or counted < 0 or counted.adjusted() >= 16:
        return Response({"detail": "counted_balance must be a non-negative supported amount."}, status=400)
    note = request.data.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > 250:
        return Response({"detail": "note must be text of at most 250 characters."}, status=400)
    shift = CashboxShift.objects.select_for_update().select_related("branch", "cashbox", "cashbox__currency", "opened_by").filter(
        pk=shift_id, organization_id=organization_id
    ).first()
    if shift is None or not can_access_branch(membership, shift.branch):
        return Response({"detail": "Shift not found."}, status=404)
    if shift.status != CashboxShift.Status.OPEN:
        return Response({"detail": "Only open shifts can be submitted for closing."}, status=409)
    if shift.opened_by_id != request.user.id:
        return Response({"detail": "Only the staff member who opened the shift can submit its closing count."}, status=403)
    box = Cashbox.objects.select_for_update().select_related("currency").filter(
        pk=shift.cashbox_id, organization_id=organization_id, is_active=True
    ).first()
    if box is None:
        return Response({"detail": "Cashbox is no longer active."}, status=409)
    quantum = Decimal("1").scaleb(-box.currency.decimal_places)
    if counted != counted.quantize(quantum):
        return Response({"detail": "Counted amount exceeds the currency decimal precision."}, status=400)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{box.id}", currency_id=box.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    expected = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    difference = counted - expected
    shift.expected_closing_balance = expected
    shift.counted_balance = counted
    shift.difference = difference
    shift.close_note = note.strip()
    shift.close_requested_by = request.user
    shift.close_requested_at = timezone.now()
    shift.status = CashboxShift.Status.PENDING_APPROVAL
    shift.save(update_fields=[
        "expected_closing_balance", "counted_balance", "difference", "close_note",
        "close_requested_by", "close_requested_at", "status",
    ])
    record_audit_event(
        organization=membership.organization, branch=shift.branch, actor=request.user,
        action="cashbox.shift.close_submitted", entity_type="cashbox_shift", entity_id=shift.id,
        payload={"reference": shift.reference, "expected_balance": str(expected),
                 "counted_balance": str(counted), "difference": str(difference), "currency": box.currency_id},
    )
    return Response({
        "id": str(shift.id), "status": shift.status, "expected_closing_balance": str(expected),
        "counted_balance": str(counted), "difference": str(difference), "currency": box.currency_id,
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cashbox_shift_action(request, organization_id, shift_id):
    if set(request.data.keys()) != {"action"} or request.data.get("action") != "approve":
        return Response({"detail": "Only the approve action is supported."}, status=400)
    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "Shift approval permission denied."}, status=403)
    shift = CashboxShift.objects.select_for_update().select_related(
        "branch", "cashbox", "cashbox__currency", "close_requested_by"
    ).filter(pk=shift_id, organization_id=organization_id).first()
    if shift is None or not can_access_branch(membership, shift.branch):
        return Response({"detail": "Shift not found."}, status=404)
    if shift.status != CashboxShift.Status.PENDING_APPROVAL:
        return Response({"detail": "Only shifts awaiting approval can be approved."}, status=409)
    if shift.close_requested_by_id == request.user.id:
        return Response({"detail": "The person submitting the shift closing cannot approve it."}, status=403)
    box = Cashbox.objects.select_for_update().select_related("currency").filter(
        pk=shift.cashbox_id, organization_id=organization_id, is_active=True
    ).first()
    if box is None:
        return Response({"detail": "Cashbox is no longer active."}, status=409)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{box.id}", currency_id=box.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    current = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if current != shift.expected_closing_balance:
        return Response({"detail": "Cashbox ledger changed after shift closing was submitted. Reopen review with a fresh count."}, status=409)
    journal = None
    difference = shift.difference or Decimal("0")
    if difference > 0:
        lines = [
            {"account_code": f"CASHBOX:{box.id}", "currency": box.currency, "debit": difference, "credit": 0, "memo": "Shift closing cash overage"},
            {"account_code": "CASH_OVERAGE", "currency": box.currency, "debit": 0, "credit": difference, "memo": "Shift closing cash overage"},
        ]
    elif difference < 0:
        shortage = abs(difference)
        lines = [
            {"account_code": "CASH_SHORTAGE", "currency": box.currency, "debit": shortage, "credit": 0, "memo": "Shift closing cash shortage"},
            {"account_code": f"CASHBOX:{box.id}", "currency": box.currency, "debit": 0, "credit": shortage, "memo": "Shift closing cash shortage"},
        ]
    else:
        lines = []
    if lines:
        journal = post_journal(
            organization=membership.organization, branch=shift.branch,
            reference=f"SHIFT-ADJ-{shift.reference[-16:]}",
            description=f"Shift closing adjustment {shift.reference}",
            created_by=request.user, lines=lines,
        )
    closed_at = timezone.now()
    changed = CashboxShift.objects.filter(
        pk=shift.pk, status=CashboxShift.Status.PENDING_APPROVAL
    ).approve_pending(approver=request.user, closed_at=closed_at, journal=journal)
    if changed != 1:
        return Response({"detail": "Shift state changed before approval."}, status=409)
    record_audit_event(
        organization=membership.organization, branch=shift.branch, actor=request.user,
        action="cashbox.shift.closed", entity_type="cashbox_shift", entity_id=shift.id,
        payload={"reference": shift.reference, "difference": str(difference),
                 "currency": box.currency_id, "journal_id": str(journal.id) if journal else None},
    )
    return Response({
        "id": str(shift.id), "status": CashboxShift.Status.CLOSED,
        "difference": str(difference), "journal_id": str(journal.id) if journal else None,
    })

@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def bank_reconciliations_api(request, organization_id):
    """Snapshot and independently approve bank statement balance reconciliations."""
    from django.utils.dateparse import parse_date
    from apps.finance.models import BankReconciliation

    if request.method == "GET":
        membership = _membership(request, organization_id, "accounting.view")
        if membership is None:
            return Response({"detail": "Bank reconciliation access denied."}, status=403)
        items = BankReconciliation.objects.filter(organization_id=organization_id).select_related(
            "bank_account", "branch", "bank_account__currency", "created_by", "approved_by"
        )
        if not membership.is_primary_admin:
            items = items.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id", "").strip()
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            items = items.filter(branch=branch)
        return Response({"reconciliations": [{
            "id": str(item.id), "bank_account_id": str(item.bank_account_id),
            "bank_code": item.bank_account.code, "bank_name": item.bank_account.bank_name,
            "account_name": item.bank_account.account_name, "branch": item.branch.name,
            "branch_id": str(item.branch_id), "currency": item.bank_account.currency_id,
            "statement_date": item.statement_date.isoformat(), "book_balance": str(item.book_balance),
            "statement_balance": str(item.statement_balance), "difference": str(item.difference),
            "status": item.status, "note": item.note, "created_by": item.created_by.get_username(),
            "approved_by": item.approved_by.get_username() if item.approved_by else None,
            "created_at": item.created_at, "approved_at": item.approved_at,
        } for item in items[:250]]})

    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "accounting.post permission is required."}, status=403)
    data = request.data
    if set(data.keys()) - {"bank_account_id", "statement_date", "statement_balance", "note"}:
        return Response({"detail": "Unknown bank reconciliation fields."}, status=400)
    bank_id = _uuid_or_none(data.get("bank_account_id"))
    statement_date = parse_date(str(data.get("statement_date", "")))
    if bank_id is None or statement_date is None:
        return Response({"detail": "A valid bank_account_id and YYYY-MM-DD statement_date are required."}, status=400)
    try:
        statement_balance = Decimal(str(data.get("statement_balance")))
    except (InvalidOperation, TypeError, ValueError):
        return Response({"detail": "statement_balance must be a valid number."}, status=400)
    if not statement_balance.is_finite() or statement_balance.adjusted() >= 16:
        return Response({"detail": "statement_balance exceeds supported ledger precision."}, status=400)
    note = data.get("note", "")
    if not isinstance(note, str) or len(note.strip()) > 250:
        return Response({"detail": "note must be text of at most 250 characters."}, status=400)
    bank = BankAccount.objects.select_for_update().select_related("branch", "currency").filter(
        pk=bank_id, organization_id=organization_id, is_active=True, branch__is_active=True
    ).first()
    if bank is None or not can_access_branch(membership, bank.branch):
        return Response({"detail": "Bank account not found."}, status=404)
    quantum = Decimal("1").scaleb(-bank.currency.decimal_places)
    if statement_balance != statement_balance.quantize(quantum):
        return Response({"detail": "Statement balance exceeds currency decimal precision."}, status=400)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__branch_id=bank.branch_id,
        journal__status=LedgerJournal.Status.POSTED, journal__created_at__date__lte=statement_date,
        account_code=f"BANK:{bank.id}", currency_id=bank.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    book_balance = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    item = BankReconciliation.objects.create(
        organization=membership.organization, branch=bank.branch, bank_account=bank,
        statement_date=statement_date, book_balance=book_balance,
        statement_balance=statement_balance, difference=statement_balance-book_balance,
        note=note.strip(), created_by=request.user,
    )
    record_audit_event(
        organization=membership.organization, branch=bank.branch, actor=request.user,
        action="bank.reconciliation.created", entity_type="bank_reconciliation", entity_id=item.id,
        payload={"bank_account_id": str(bank.id), "statement_date": statement_date.isoformat(),
                 "book_balance": str(book_balance), "statement_balance": str(statement_balance),
                 "difference": str(item.difference)},
    )
    return Response({
        "id": str(item.id), "statement_date": item.statement_date.isoformat(),
        "book_balance": str(item.book_balance), "statement_balance": str(item.statement_balance),
        "difference": str(item.difference), "status": item.status,
    }, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def bank_reconciliation_action(request, organization_id, reconciliation_id):
    from apps.finance.models import BankReconciliation

    if set(request.data.keys()) != {"action"} or request.data.get("action") != "approve":
        return Response({"detail": "Only the approve action is supported."}, status=400)
    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "Bank reconciliation approval permission denied."}, status=403)
    item = BankReconciliation.objects.select_for_update().select_related(
        "bank_account", "branch", "bank_account__currency", "created_by"
    ).filter(pk=reconciliation_id, organization_id=organization_id).first()
    if item is None or not can_access_branch(membership, item.branch):
        return Response({"detail": "Bank reconciliation not found."}, status=404)
    if item.status != BankReconciliation.Status.PENDING:
        return Response({"detail": "Only pending reconciliations can be approved."}, status=409)
    if item.created_by_id == request.user.id:
        return Response({"detail": "The person who created the reconciliation cannot approve it."}, status=403)
    bank = BankAccount.objects.select_for_update().filter(
        pk=item.bank_account_id, organization_id=organization_id, is_active=True
    ).first()
    if bank is None:
        return Response({"detail": "Bank account is no longer active."}, status=409)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__branch_id=item.branch_id,
        journal__status=LedgerJournal.Status.POSTED, journal__created_at__date__lte=item.statement_date,
        account_code=f"BANK:{bank.id}", currency_id=bank.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    current_book = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if current_book != item.book_balance:
        return Response({"detail": "Bank ledger changed after this reconciliation was created. Create a new reconciliation."}, status=409)
    if item.difference != 0:
        return Response({"detail": "Statement and ledger balances do not match. Record and post missing bank transactions before approval."}, status=409)
    approved_at = timezone.now()
    changed = BankReconciliation.objects.filter(
        pk=item.pk, status=BankReconciliation.Status.PENDING
    ).approve_matched(approver=request.user, approved_at=approved_at)
    if changed != 1:
        return Response({"detail": "Reconciliation state changed before approval."}, status=409)
    record_audit_event(
        organization=membership.organization, branch=item.branch, actor=request.user,
        action="bank.reconciliation.approved", entity_type="bank_reconciliation", entity_id=item.id,
        payload={"bank_account_id": str(bank.id), "statement_date": item.statement_date.isoformat(),
                 "difference": str(item.difference)},
    )
    return Response({"id": str(item.id), "status": BankReconciliation.Status.RECONCILED,
                     "difference": str(item.difference), "approved_at": approved_at})




@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cash_vouchers_api(request, organization_id):
    """Create and list operating cash income/expense vouchers."""
    if request.method == "GET":
        membership = _membership(request, organization_id, "accounting.view")
        if membership is None:
            return Response({"detail": "Cash voucher access denied."}, status=403)
        items = CashVoucher.objects.filter(organization_id=organization_id).select_related(
            "branch", "cashbox", "cashbox__currency", "created_by", "approved_by"
        )
        if not membership.is_primary_admin:
            items = items.filter(branch_id__in=membership.branch_access.values_list("branch_id", flat=True))
        branch_id = request.query_params.get("branch_id", "").strip()
        if branch_id:
            branch = _branch_for(membership, branch_id)
            if branch is None:
                return Response({"detail": "Branch access denied."}, status=403)
            items = items.filter(branch=branch)
        return Response({"vouchers": [{
            "id": str(item.id), "reference": item.reference, "kind": item.kind,
            "category_code": item.category_code, "description": item.description,
            "amount": str(item.amount), "currency": item.cashbox.currency_id,
            "cashbox": item.cashbox.name, "branch": item.branch.name,
            "branch_id": str(item.branch_id), "status": item.status,
            "created_by": item.created_by.get_username(),
            "approved_by": item.approved_by.get_username() if item.approved_by else None,
            "created_at": item.created_at, "approved_at": item.approved_at,
            "journal_id": str(item.journal_id) if item.journal_id else None,
        } for item in items[:300]]})

    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "accounting.post permission is required."}, status=403)
    data = request.data
    allowed = {"kind", "category_code", "description", "amount", "cashbox_id"}
    if set(data.keys()) - allowed:
        return Response({"detail": "Unknown cash voucher fields."}, status=400)
    kind = data.get("kind")
    if kind not in (CashVoucher.Kind.EXPENSE, CashVoucher.Kind.INCOME):
        return Response({"detail": "kind must be expense or income."}, status=400)
    category = data.get("category_code")
    if not isinstance(category, str) or not re.fullmatch(r"[A-Za-z0-9_-]{2,40}", category):
        return Response({"detail": "category_code must contain 2-40 letters, numbers, underscores or hyphens."}, status=400)
    description = data.get("description")
    if not isinstance(description, str) or not description.strip() or len(description.strip()) > 250:
        return Response({"detail": "description is required and must be at most 250 characters."}, status=400)
    cashbox_id = _uuid_or_none(data.get("cashbox_id"))
    if cashbox_id is None:
        return Response({"detail": "A valid cashbox_id is required."}, status=400)
    try:
        amount = _decimal(data.get("amount"), "amount")
    except ValueError as exc:
        return Response({"detail": str(exc)}, status=400)
    cashbox = Cashbox.objects.select_for_update().select_related("branch", "currency").filter(
        pk=cashbox_id, organization_id=organization_id, is_active=True, branch__is_active=True
    ).first()
    if cashbox is None or not can_access_branch(membership, cashbox.branch):
        return Response({"detail": "Cashbox not found."}, status=404)
    if amount.adjusted() >= 16:
        return Response({"detail": "Amount exceeds supported ledger precision."}, status=400)
    quantum = Decimal("1").scaleb(-cashbox.currency.decimal_places)
    if amount != amount.quantize(quantum):
        return Response({"detail": "Amount exceeds currency decimal precision."}, status=400)
    reference = ("EXP-" if kind == CashVoucher.Kind.EXPENSE else "INC-") + uuid.uuid4().hex[:20].upper()
    voucher = CashVoucher.objects.create(
        organization=membership.organization, branch=cashbox.branch, cashbox=cashbox,
        reference=reference, kind=kind, category_code=category.upper(),
        description=description.strip(), amount=amount, created_by=request.user,
    )
    record_audit_event(
        organization=membership.organization, branch=cashbox.branch, actor=request.user,
        action="cash_voucher.created", entity_type="cash_voucher", entity_id=voucher.id,
        payload={"reference": reference, "kind": kind, "category_code": voucher.category_code,
                 "amount": str(amount), "currency": cashbox.currency_id, "cashbox_id": str(cashbox.id)},
    )
    return Response({
        "id": str(voucher.id), "reference": reference, "kind": kind,
        "amount": str(amount), "currency": cashbox.currency_id, "status": voucher.status,
    }, status=201)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def cash_voucher_action(request, organization_id, voucher_id):
    if set(request.data.keys()) != {"action"} or request.data.get("action") != "approve":
        return Response({"detail": "Only the approve action is supported."}, status=400)
    membership = _membership(request, organization_id, "accounting.post")
    if membership is None:
        return Response({"detail": "Cash voucher approval permission denied."}, status=403)
    voucher = CashVoucher.objects.select_for_update().select_related(
        "cashbox", "cashbox__currency", "branch", "created_by"
    ).filter(pk=voucher_id, organization_id=organization_id).first()
    if voucher is None or not can_access_branch(membership, voucher.branch):
        return Response({"detail": "Cash voucher not found."}, status=404)
    if voucher.status != CashVoucher.Status.PENDING:
        return Response({"detail": "Only pending vouchers can be approved."}, status=409)
    if voucher.created_by_id == request.user.id:
        return Response({"detail": "The voucher creator cannot approve their own voucher."}, status=403)
    box = Cashbox.objects.select_for_update().select_related("currency").filter(
        pk=voucher.cashbox_id, organization_id=organization_id, is_active=True
    ).first()
    if box is None:
        return Response({"detail": "Cashbox is no longer active."}, status=409)
    totals = LedgerEntry.objects.filter(
        journal__organization_id=organization_id, journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{box.id}", currency_id=box.currency_id,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    balance = (totals["debit"] or Decimal("0")) - (totals["credit"] or Decimal("0"))
    if voucher.kind == CashVoucher.Kind.EXPENSE:
        if balance < voucher.amount:
            return Response({"detail": "Insufficient cashbox balance for this expense."}, status=409)
        lines = [
            {"account_code": f"OPERATING_EXPENSE:{voucher.category_code}", "currency": box.currency,
             "debit": voucher.amount, "credit": 0, "memo": voucher.description},
            {"account_code": f"CASHBOX:{box.id}", "currency": box.currency,
             "debit": 0, "credit": voucher.amount, "memo": voucher.description},
        ]
    else:
        lines = [
            {"account_code": f"CASHBOX:{box.id}", "currency": box.currency,
             "debit": voucher.amount, "credit": 0, "memo": voucher.description},
            {"account_code": f"OPERATING_INCOME:{voucher.category_code}", "currency": box.currency,
             "debit": 0, "credit": voucher.amount, "memo": voucher.description},
        ]
    journal = post_journal(
        organization=membership.organization, branch=voucher.branch,
        reference=f"VCH-{voucher.reference[-20:]}",
        description=f"{'Expense' if voucher.kind == CashVoucher.Kind.EXPENSE else 'Income'}: {voucher.description}",
        created_by=request.user, lines=lines,
    )
    approved_at = timezone.now()
    changed = CashVoucher.objects.filter(pk=voucher.pk, status=CashVoucher.Status.PENDING).post_pending(
        approver=request.user, approved_at=approved_at, journal=journal,
    )
    if changed != 1:
        return Response({"detail": "Voucher state changed before approval."}, status=409)
    record_audit_event(
        organization=membership.organization, branch=voucher.branch, actor=request.user,
        action="cash_voucher.posted", entity_type="cash_voucher", entity_id=voucher.id,
        payload={"reference": voucher.reference, "kind": voucher.kind,
                 "category_code": voucher.category_code, "amount": str(voucher.amount),
                 "currency": box.currency_id, "journal_id": str(journal.id)},
    )
    return Response({"id": str(voucher.id), "status": CashVoucher.Status.POSTED,
                     "journal_id": str(journal.id), "approved_at": approved_at})
