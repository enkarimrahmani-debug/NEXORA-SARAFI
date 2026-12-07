from collections import defaultdict
import hashlib
import json
from decimal import Decimal, InvalidOperation
from django.db import transaction
from django.utils import timezone
from django.db.models import Sum
from apps.finance.models import (
    Cashbox, ExchangeTransaction, LedgerJournal, LedgerEntry, AuditEvent,
)


@transaction.atomic
@transaction.atomic
def record_audit_event(*, organization, branch, actor, action, entity_type, entity_id, payload):
    """Append a tenant-scoped SHA-256 hash-chained audit event."""
    from apps.organizations.models import Organization
    locked_org = Organization.objects.select_for_update().get(pk=organization.pk)
    previous = AuditEvent.objects.filter(organization=locked_org).order_by("-sequence").first()
    previous_hash = previous.event_hash if previous else ""
    sequence = previous.sequence + 1 if previous else 1
    canonical = json.dumps({
        "organization_id": str(locked_org.pk),
        "branch_id": str(branch.pk) if branch else None,
        "actor_id": str(actor.pk) if actor else None,
        "sequence": sequence,
        "action": action,
        "entity_type": entity_type,
        "entity_id": str(entity_id),
        "payload": payload,
        "previous_hash": previous_hash,
    }, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    event_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return AuditEvent.objects.create(
        organization=locked_org, branch=branch, actor=actor, sequence=sequence,
        action=action, entity_type=entity_type, entity_id=str(entity_id),
        payload=payload, previous_hash=previous_hash, event_hash=event_hash,
    )


@transaction.atomic
def post_journal(*, organization, branch, reference, lines, description="", created_by=None, source_transaction=None):
    """Create an immutable balanced journal; balance is checked per currency."""
    if branch.organization_id != organization.id:
        raise ValueError("Branch does not belong to this organization.")
    if not branch.is_active:
        raise ValueError("Cannot post financial entries to an inactive branch.")
    if source_transaction and (
        source_transaction.organization_id != organization.id
        or source_transaction.branch_id != branch.id
    ):
        raise ValueError("Source transaction must belong to the journal organization and branch.")
    if not lines or len(lines) < 2:
        raise ValueError("A journal requires at least two entries.")

    totals = defaultdict(lambda: {"debit": Decimal("0"), "credit": Decimal("0")})
    normalized = []
    for line in lines:
        currency = line["currency"]
        debit = Decimal(str(line.get("debit", 0)))
        credit = Decimal(str(line.get("credit", 0)))
        if not debit.is_finite() or not credit.is_finite():
            raise ValueError("Journal amounts must be finite.")
        if debit < 0 or credit < 0 or (debit == 0) == (credit == 0):
            raise ValueError("Each entry must have exactly one positive debit or credit.")
        if not line.get("account_code"):
            raise ValueError("Every journal line requires an account code.")
        totals[currency.pk]["debit"] += debit
        totals[currency.pk]["credit"] += credit
        normalized.append((line, currency, debit, credit))

    for currency_code, amounts in totals.items():
        if amounts["debit"] != amounts["credit"]:
            raise ValueError(f"Journal is unbalanced for currency {currency_code}.")

    journal = LedgerJournal.objects.create(
        organization=organization, branch=branch, reference=reference,
        description=description, created_by=created_by,
        source_transaction=source_transaction,
    )
    LedgerEntry.objects.bulk_create([
        LedgerEntry(
            journal=journal, branch=branch, account_code=line["account_code"],
            currency=currency, debit=debit, credit=credit,
            memo=line.get("memo", ""),
        )
        for line, currency, debit, credit in normalized
    ])
    posted_at = timezone.now()
    LedgerJournal.objects.filter(pk=journal.pk, status=LedgerJournal.Status.DRAFT).update(
        status=LedgerJournal.Status.POSTED, posted_at=posted_at
    )
    journal.refresh_from_db(fields=["status", "posted_at"])
    return journal


@transaction.atomic
def post_exchange_transaction(*, transaction_id, organization, user):
    txn = ExchangeTransaction.objects.select_for_update().select_related(
        "branch", "from_currency", "to_currency", "from_cashbox", "to_cashbox"
    ).get(id=transaction_id, organization=organization)
    if txn.status != ExchangeTransaction.Status.DRAFT:
        raise ValueError("Only draft transactions can be posted.")
    if not txn.branch.is_active:
        raise ValueError("Cannot post a transaction for an inactive branch.")
    if not txn.from_cashbox_id or not txn.to_cashbox_id:
        raise ValueError("Both source and destination cashboxes are required before posting.")
    if txn.from_cashbox_id == txn.to_cashbox_id:
        raise ValueError("Source and destination cashboxes must be different.")
    locked_boxes = {
        box.pk: box
        for box in Cashbox.objects.select_for_update().filter(
            pk__in=[txn.from_cashbox_id, txn.to_cashbox_id]
        ).order_by("pk")
    }
    from_box = locked_boxes.get(txn.from_cashbox_id)
    to_box = locked_boxes.get(txn.to_cashbox_id)
    if from_box is None or to_box is None:
        raise ValueError("Transaction cashboxes no longer exist.")
    destination_totals = LedgerEntry.objects.filter(
        journal__organization=organization,
        journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{to_box.id}",
        currency=txn.to_currency,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    available = (destination_totals["debit"] or Decimal("0")) - (destination_totals["credit"] or Decimal("0"))
    if available < txn.to_amount:
        raise ValueError("Insufficient balance in the destination cashbox.")

    for box, currency in ((from_box, txn.from_currency), (to_box, txn.to_currency)):
        if not box.is_active or box.organization_id != txn.organization_id or box.branch_id != txn.branch_id:
            raise ValueError("Cashboxes must be active and belong to the transaction branch.")
        if box.currency_id != currency.pk:
            raise ValueError("Cashbox currency does not match transaction currency.")

    journal = post_journal(
        organization=organization,
        branch=txn.branch,
        reference=f"TX-{txn.reference}",
        description=f"Exchange {txn.kind}: {txn.reference}",
        created_by=user,
        source_transaction=txn,
        lines=[
            {
                "account_code": f"CASHBOX:{txn.from_cashbox_id}",
                "currency": txn.from_currency,
                "debit": txn.from_amount, "credit": 0,
                "memo": "Currency received into source cashbox",
            },
            {
                "account_code": "FX_CLEARING",
                "currency": txn.from_currency,
                "debit": 0, "credit": txn.from_amount,
                "memo": "Exchange clearing - source currency",
            },
            {
                "account_code": "FX_CLEARING",
                "currency": txn.to_currency,
                "debit": txn.to_amount, "credit": 0,
                "memo": "Exchange clearing - destination currency",
            },
            {
                "account_code": f"CASHBOX:{txn.to_cashbox_id}",
                "currency": txn.to_currency,
                "debit": 0, "credit": txn.to_amount,
                "memo": "Currency paid from destination cashbox",
            },
        ],
    )
    posted_at = timezone.now()
    changed = ExchangeTransaction.objects.filter(
        pk=txn.pk, status=ExchangeTransaction.Status.DRAFT
    ).update(status=ExchangeTransaction.Status.POSTED, posted_at=posted_at)
    if changed != 1:
        raise ValueError("Transaction state changed before posting.")
    txn.refresh_from_db(fields=["status", "posted_at"])
    record_audit_event(
        organization=organization, branch=txn.branch, actor=user,
        action="exchange_transaction.posted", entity_type="exchange_transaction",
        entity_id=txn.id, payload={"reference": txn.reference, "journal_id": str(journal.id), "from_amount": str(txn.from_amount), "from_currency": txn.from_currency_id, "to_amount": str(txn.to_amount), "to_currency": txn.to_currency_id},
    )
    return txn, journal


@transaction.atomic
def reverse_exchange_transaction(*, transaction_id, organization, user, reason):
    txn = ExchangeTransaction.objects.select_for_update().select_related("branch").get(
        id=transaction_id, organization=organization
    )
    if txn.status != ExchangeTransaction.Status.POSTED:
        raise ValueError("Only posted transactions can be reversed.")
    original = LedgerJournal.objects.select_for_update().get(source_transaction=txn)
    if original.status != LedgerJournal.Status.POSTED:
        raise ValueError("Original journal is not posted.")
    locked_boxes = {
        box.pk: box
        for box in Cashbox.objects.select_for_update().filter(
            pk__in=[txn.from_cashbox_id, txn.to_cashbox_id]
        ).order_by("pk")
    }
    source_box = locked_boxes.get(txn.from_cashbox_id)
    if source_box is None:
        raise ValueError("Original source cashbox no longer exists.")
    source_totals = LedgerEntry.objects.filter(
        journal__organization=organization,
        journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{source_box.id}",
        currency=txn.from_currency,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    source_available = (source_totals["debit"] or Decimal("0")) - (source_totals["credit"] or Decimal("0"))
    if source_available < txn.from_amount:
        raise ValueError("Insufficient source cashbox balance to safely reverse this transaction.")
    if not reason or not reason.strip():
        raise ValueError("A reversal reason is required.")
    if len(reason.strip()) > 180:
        raise ValueError("Reversal reason must be 180 characters or fewer.")

    reversal = LedgerJournal.objects.create(
        organization=organization,
        branch=txn.branch,
        reference=f"REV-{txn.reference}",
        description=f"Reversal of {txn.reference}: {reason.strip()}",
        status=LedgerJournal.Status.DRAFT,
        created_by=user,
    )
    original_lines = list(original.entries.select_related("currency").all())
    LedgerEntry.objects.bulk_create([
        LedgerEntry(
            journal=reversal,
            branch=txn.branch,
            account_code=entry.account_code,
            currency=entry.currency,
            debit=entry.credit,
            credit=entry.debit,
            memo=f"Reversal: {entry.memo}"[:200],
        )
        for entry in original_lines
    ])
    reversal_posted_at = timezone.now()
    LedgerJournal.objects.filter(pk=reversal.pk, status=LedgerJournal.Status.DRAFT).update(
        status=LedgerJournal.Status.POSTED, posted_at=reversal_posted_at
    )
    reversal.refresh_from_db(fields=["status", "posted_at"])

    txn.status = ExchangeTransaction.Status.REVERSED
    txn.save(update_fields=["status"])
    record_audit_event(
        organization=organization, branch=txn.branch, actor=user,
        action="exchange_transaction.reversed", entity_type="exchange_transaction",
        entity_id=txn.id, payload={"reference": txn.reference, "reversal_journal_id": str(reversal.id), "reason": reason.strip()},
    )
    return txn, reversal


def verify_audit_chain(organization):
    """Return (is_valid, first_invalid_event_id) for the organization's full chain."""
    from apps.finance.models import AuditEvent
    expected_previous = ""
    for event in AuditEvent.objects.filter(organization=organization).select_related("branch", "actor").order_by("sequence"):
        canonical = json.dumps({
            "organization_id": str(organization.pk),
            "branch_id": str(event.branch_id) if event.branch_id else None,
            "actor_id": str(event.actor_id) if event.actor_id else None,
            "sequence": event.sequence,
            "action": event.action,
            "entity_type": event.entity_type,
            "entity_id": str(event.entity_id),
            "payload": event.payload,
            "previous_hash": expected_previous,
        }, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
        calculated = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if event.previous_hash != expected_previous or event.event_hash != calculated:
            return False, str(event.id)
        expected_previous = event.event_hash
    return True, None
