from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from apps.finance.models import Cashbox, LedgerEntry, LedgerJournal
from apps.finance.services import post_journal, record_audit_event
from apps.remittances.models import Remittance


@transaction.atomic
def approve_remittance(*, remittance_id, organization, user):
    from apps.organizations.models import Organization
    organization = Organization.objects.select_for_update().get(pk=organization.pk)
    item = Remittance.objects.select_for_update().select_related(
        "origin_branch", "destination_branch", "currency", "source_cashbox", "agent"
    ).get(pk=remittance_id, organization=organization)
    if item.status != Remittance.Status.PENDING:
        raise ValueError("Only pending remittances can be approved.")
    if item.created_by_id == user.pk:
        raise ValueError("The creator cannot approve their own remittance.")
    if not item.origin_branch.is_active or not item.destination_branch.is_active:
        raise ValueError("Both remittance branches must be active.")
    source = Cashbox.objects.select_for_update().get(
        pk=item.source_cashbox_id, organization=organization
    )
    if not source.is_active or source.branch_id != item.origin_branch_id or source.currency_id != item.currency_id:
        raise ValueError("The source cashbox is no longer valid.")
    if item.agent_id and (not item.agent.is_active or item.agent.branch_id != item.destination_branch_id):
        raise ValueError("The assigned destination agent is no longer valid.")

    journal = post_journal(
        organization=organization,
        branch=item.origin_branch,
        reference=f"REM-FUND-{item.reference}",
        description=f"Funds received for remittance {item.reference}",
        created_by=user,
        lines=[
            {"account_code": f"CASHBOX:{source.id}", "currency": item.currency, "debit": item.amount, "credit": 0, "memo": "Remittance funds received"},
            {"account_code": "REMITTANCE_PAYABLE", "currency": item.currency, "debit": 0, "credit": item.amount, "memo": f"Payable for {item.reference}"},
        ],
    )
    changed = Remittance.objects.filter(
        pk=item.pk, status=Remittance.Status.PENDING
    ).update(
        status=Remittance.Status.APPROVED, approved_by=user, approved_at=timezone.now()
    )
    if changed != 1:
        raise ValueError("Remittance state changed before approval.")
    item.refresh_from_db(fields=["status", "approved_by", "approved_at"])
    record_audit_event(
        organization=organization, branch=item.origin_branch, actor=user,
        action="remittance.approved", entity_type="remittance", entity_id=item.pk,
        payload={"reference": item.reference, "amount": str(item.amount), "currency": item.currency_id, "journal_id": str(journal.pk)},
    )
    return item, journal


@transaction.atomic
def pay_remittance(*, remittance_id, organization, user, payout_cashbox_id):
    from apps.organizations.models import Organization
    organization = Organization.objects.select_for_update().get(pk=organization.pk)
    item = Remittance.objects.select_for_update().select_related(
        "origin_branch", "destination_branch", "currency"
    ).get(pk=remittance_id, organization=organization)
    if item.status != Remittance.Status.APPROVED:
        raise ValueError("Only approved remittances can be paid.")
    if not item.destination_branch.is_active:
        raise ValueError("Cannot pay a remittance to an inactive destination branch.")
    destination = Cashbox.objects.select_for_update().select_related(
        "branch", "currency"
    ).get(pk=payout_cashbox_id, organization=organization)
    if not destination.is_active or destination.branch_id != item.destination_branch_id:
        raise ValueError("Payout cashbox must be active and belong to the destination branch.")
    if destination.currency_id != item.currency_id:
        raise ValueError("Payout cashbox currency must match the remittance currency.")

    payable = LedgerEntry.objects.filter(
        journal__organization=organization,
        journal__status=LedgerJournal.Status.POSTED,
        account_code="REMITTANCE_PAYABLE",
        currency=item.currency,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    outstanding = (payable["credit"] or Decimal("0")) - (payable["debit"] or Decimal("0"))
    if outstanding < item.amount:
        raise ValueError("Remittance payable balance is insufficient.")

    cash = LedgerEntry.objects.filter(
        journal__organization=organization,
        journal__status=LedgerJournal.Status.POSTED,
        account_code=f"CASHBOX:{destination.pk}",
        currency=item.currency,
    ).aggregate(debit=Sum("debit"), credit=Sum("credit"))
    available = (cash["debit"] or Decimal("0")) - (cash["credit"] or Decimal("0"))
    if available < item.amount:
        raise ValueError("Insufficient funds in the payout cashbox.")

    journal = post_journal(
        organization=organization,
        branch=item.destination_branch,
        reference=f"REM-PAY-{item.reference}",
        description=f"Remittance payout {item.reference}",
        created_by=user,
        lines=[
            {"account_code": "REMITTANCE_PAYABLE", "currency": item.currency, "debit": item.amount, "credit": 0, "memo": f"Settle {item.reference}"},
            {"account_code": f"CASHBOX:{destination.pk}", "currency": item.currency, "debit": 0, "credit": item.amount, "memo": "Remittance paid to receiver"},
        ],
    )
    changed = Remittance.objects.filter(
        pk=item.pk, status=Remittance.Status.APPROVED
    ).update(
        status=Remittance.Status.PAID, payout_cashbox=destination,
        paid_by=user, paid_at=timezone.now()
    )
    if changed != 1:
        raise ValueError("Remittance state changed before payout.")
    item.refresh_from_db(fields=["status", "payout_cashbox", "paid_by", "paid_at"])
    record_audit_event(
        organization=organization, branch=item.destination_branch, actor=user,
        action="remittance.paid", entity_type="remittance", entity_id=item.pk,
        payload={"reference": item.reference, "amount": str(item.amount), "currency": item.currency_id, "cashbox_id": str(destination.pk), "journal_id": str(journal.pk)},
    )
    return item, journal
