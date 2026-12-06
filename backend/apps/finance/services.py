from collections import defaultdict
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from apps.finance.models import LedgerJournal, LedgerEntry


@transaction.atomic
def post_journal(*, organization, branch, reference, lines, description="", created_by=None, source_transaction=None):
    """
    Post balanced, append-only double-entry lines.
    Each line: {account_code, currency, debit, credit, memo?}.
    Debits and credits must balance separately for every currency.
    """
    if branch.organization_id != organization.id:
        raise ValueError("Branch does not belong to this organization.")
    if not lines or len(lines) < 2:
        raise ValueError("A journal requires at least two entries.")

    totals = defaultdict(lambda: {"debit": Decimal("0"), "credit": Decimal("0")})
    normalized = []
    for line in lines:
        currency = line["currency"]
        debit = Decimal(str(line.get("debit", 0)))
        credit = Decimal(str(line.get("credit", 0)))
        if debit < 0 or credit < 0 or (debit == 0) == (credit == 0):
            raise ValueError("Each entry must have exactly one positive debit or credit.")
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
    journal.status = LedgerJournal.Status.POSTED
    journal.posted_at = timezone.now()
    journal.save(update_fields=["status", "posted_at"])
    return journal
