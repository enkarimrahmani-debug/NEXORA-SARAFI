import uuid
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Currency(models.Model):
    code = models.CharField(max_length=8, primary_key=True)
    name = models.CharField(max_length=80)
    symbol = models.CharField(max_length=12, blank=True)
    decimal_places = models.PositiveSmallIntegerField(default=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} - {self.name}"


class ExchangeRate(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="exchange_rates")
    branch = models.ForeignKey("branches.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="exchange_rates")
    base_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="base_rates")
    quote_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="quote_rates")
    buy_rate = models.DecimalField(max_digits=24, decimal_places=10, validators=[MinValueValidator(0)])
    sell_rate = models.DecimalField(max_digits=24, decimal_places=10, validators=[MinValueValidator(0)])
    effective_at = models.DateTimeField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-effective_at", "-created_at"]
        indexes = [models.Index(fields=["organization", "branch", "effective_at"])]
        constraints = [
            models.CheckConstraint(condition=~Q(base_currency=models.F("quote_currency")), name="rate_currencies_differ"),
            models.CheckConstraint(condition=Q(buy_rate__gt=0) & Q(sell_rate__gt=0), name="rate_values_positive"),
        ]

    def save(self, *args, **kwargs):
        if self.pk and ExchangeRate.objects.filter(pk=self.pk).exists():
            raise ValueError("Exchange rates are historical records; create a new rate instead.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Exchange rates cannot be deleted; deactivate them instead.")

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.branch_id and self.organization_id and self.branch.organization_id != self.organization_id:
            raise ValidationError("Rate branch must belong to its organization.")


class Customer(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        BLOCKED = "blocked", "Blocked"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="customers")
    customer_no = models.CharField(max_length=40)
    full_name = models.CharField(max_length=180)
    phone = models.CharField(max_length=40, blank=True)
    national_id = models.CharField(max_length=80, blank=True)
    address = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["full_name"]
        constraints = [models.UniqueConstraint(fields=["organization", "customer_no"], name="uniq_customer_no_per_org")]
        indexes = [models.Index(fields=["organization", "full_name"]), models.Index(fields=["organization", "phone"])]



class BankAccount(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="bank_accounts")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="bank_accounts")
    code = models.CharField(max_length=30)
    bank_name = models.CharField(max_length=120)
    account_name = models.CharField(max_length=160)
    account_number = models.CharField(max_length=80)
    currency = models.ForeignKey(Currency, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["bank_name", "account_name"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="uniq_bank_account_code_per_org"),
            models.UniqueConstraint(fields=["organization", "bank_name", "account_number"], name="uniq_bank_account_number_per_org"),
        ]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = BankAccount.objects.filter(pk=self.pk).first()
            if previous:
                has_history = LedgerEntry.objects.filter(account_code=f"BANK:{self.pk}").exists()
                if has_history and any(getattr(self, field) != getattr(previous, field) for field in (
                    "organization_id", "branch_id", "code", "bank_name", "account_number", "currency_id"
                )):
                    raise ValueError("Bank account identity and currency are locked after financial use.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Bank accounts cannot be deleted; deactivate them instead.")

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.branch_id and self.organization_id and self.branch.organization_id != self.organization_id:
            raise ValidationError("Bank account branch must belong to its organization.")



class BankReconciliationQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValueError("Bank reconciliations must use the approval workflow.")

    def delete(self):
        raise ValueError("Bank reconciliations cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("Bank reconciliations must use the approval workflow.")

    def bulk_create(self, objs, **kwargs):
        raise ValueError("Create reconciliations through the API.")

    def approve_matched(self, *, approver, approved_at):
        pending = self.filter(status="pending")
        return models.QuerySet.update(
            pending, status="reconciled", approved_by=approver, approved_at=approved_at
        )


class BankReconciliationManager(models.Manager.from_queryset(BankReconciliationQuerySet)):
    pass


class BankReconciliation(models.Model):
    objects = BankReconciliationManager()

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        RECONCILED = "reconciled", "Reconciled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="bank_reconciliations")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="bank_reconciliations")
    bank_account = models.ForeignKey(BankAccount, on_delete=models.PROTECT, related_name="reconciliations")
    statement_date = models.DateField()
    book_balance = models.DecimalField(max_digits=24, decimal_places=8)
    statement_balance = models.DecimalField(max_digits=24, decimal_places=8)
    difference = models.DecimalField(max_digits=24, decimal_places=8)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    note = models.CharField(max_length=250, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bank_reconciliations_created")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="bank_reconciliations_approved")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-statement_date", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(difference=models.F("statement_balance") - models.F("book_balance")),
                name="bank_recon_difference_matches",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="pending", approved_by__isnull=True, approved_at__isnull=True)
                    | Q(status="reconciled", approved_by__isnull=False, approved_at__isnull=False, difference=0)
                ),
                name="bank_recon_state_valid",
            ),
        ]
        indexes = [models.Index(fields=["organization", "branch", "status", "statement_date"])]

    def save(self, *args, **kwargs):
        if self.pk and BankReconciliation.objects.filter(pk=self.pk).exists():
            raise ValueError("Bank reconciliation records are immutable; use the approval workflow.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Bank reconciliation records cannot be deleted.")


class Cashbox(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="cashboxes")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="cashboxes")
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=100)
    currency = models.ForeignKey(Currency, on_delete=models.PROTECT)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(fields=["organization", "code"], name="uniq_cashbox_code_per_org")]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = Cashbox.objects.filter(pk=self.pk).first()
            if previous:
                has_financial_history = (
                    LedgerEntry.objects.filter(account_code=f"CASHBOX:{self.pk}").exists()
                    or ExchangeTransaction.objects.filter(
                        models.Q(from_cashbox_id=self.pk) | models.Q(to_cashbox_id=self.pk)
                    ).exists()
                )
                if has_financial_history and (
                    self.organization_id != previous.organization_id
                    or self.branch_id != previous.branch_id
                    or self.currency_id != previous.currency_id
                    or self.code != previous.code
                ):
                    raise ValueError("Cashbox organization, branch, currency and code are locked after financial use.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Cashboxes cannot be deleted; deactivate them instead.")

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.branch_id and self.organization_id and self.branch.organization_id != self.organization_id:
            raise ValidationError("Cashbox branch must belong to its organization.")


class ExchangeTransaction(models.Model):
    class Kind(models.TextChoices):
        BUY = "buy", "Buy"
        SELL = "sell", "Sell"
        EXCHANGE = "exchange", "Exchange"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Posted"
        REVERSED = "reversed", "Reversed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="exchange_transactions")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="exchange_transactions")
    reference = models.CharField(max_length=50)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.PROTECT, related_name="transactions")
    from_cashbox = models.ForeignKey("Cashbox", null=True, blank=True, on_delete=models.PROTECT, related_name="outgoing_transactions")
    to_cashbox = models.ForeignKey("Cashbox", null=True, blank=True, on_delete=models.PROTECT, related_name="incoming_transactions")
    from_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="outgoing_transactions")
    to_currency = models.ForeignKey(Currency, on_delete=models.PROTECT, related_name="incoming_transactions")
    from_amount = models.DecimalField(max_digits=24, decimal_places=8, validators=[MinValueValidator(0)])
    rate = models.DecimalField(max_digits=24, decimal_places=10, validators=[MinValueValidator(0)])
    to_amount = models.DecimalField(max_digits=24, decimal_places=8, validators=[MinValueValidator(0)])
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="created_exchange_transactions")
    created_at = models.DateTimeField(auto_now_add=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    reversed_transaction = models.OneToOneField("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversal")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "reference"], name="uniq_exchange_reference_per_org"),
            models.CheckConstraint(condition=Q(from_amount__gt=0) & Q(to_amount__gt=0) & Q(rate__gt=0), name="exchange_amounts_positive"),
            models.CheckConstraint(condition=~Q(from_currency=models.F("to_currency")), name="exchange_currencies_differ"),
        ]
        indexes = [models.Index(fields=["organization", "branch", "created_at"]), models.Index(fields=["organization", "status"])]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = ExchangeTransaction.objects.filter(pk=self.pk).first()
            if previous and previous.status == self.Status.DRAFT and self.status != self.Status.DRAFT:
                raise ValueError("Use the transaction posting service to post a draft.")
            if previous and previous.status != self.Status.DRAFT:
                allowed_reversal = (
                    previous.status == self.Status.POSTED
                    and self.status == self.Status.REVERSED
                    and self.reference == previous.reference
                    and self.from_amount == previous.from_amount
                    and self.to_amount == previous.to_amount
                    and self.rate == previous.rate
                    and self.from_currency_id == previous.from_currency_id
                    and self.to_currency_id == previous.to_currency_id
                    and self.branch_id == previous.branch_id
                    and self.organization_id == previous.organization_id
                    and self.kind == previous.kind
                    and self.customer_id == previous.customer_id
                    and self.from_cashbox_id == previous.from_cashbox_id
                    and self.to_cashbox_id == previous.to_cashbox_id
                    and self.created_by_id == previous.created_by_id
                    and self.posted_at == previous.posted_at
                    and self.reversed_transaction_id == previous.reversed_transaction_id
                )
                if not allowed_reversal:
                    raise ValueError("Posted transactions are immutable; use the reversal workflow.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Exchange transactions cannot be deleted; use a reversal workflow.")

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.branch_id and self.organization_id and self.branch.organization_id != self.organization_id:
            raise ValidationError("Transaction branch must belong to its organization.")
        if self.customer_id and self.organization_id and self.customer.organization_id != self.organization_id:
            raise ValidationError("Customer must belong to the transaction organization.")
        for cashbox in (self.from_cashbox, self.to_cashbox):
            if cashbox and (cashbox.organization_id != self.organization_id or cashbox.branch_id != self.branch_id):
                raise ValidationError("Transaction cashboxes must belong to its organization and branch.")
        if self.from_cashbox_id and self.from_cashbox.currency_id != self.from_currency_id:
            raise ValidationError("Source cashbox currency must match source currency.")
        if self.to_cashbox_id and self.to_cashbox.currency_id != self.to_currency_id:
            raise ValidationError("Destination cashbox currency must match destination currency.")


class LedgerJournal(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        POSTED = "posted", "Posted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="ledger_journals")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="ledger_journals")
    reference = models.CharField(max_length=60)
    description = models.CharField(max_length=250, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)
    source_transaction = models.OneToOneField(ExchangeTransaction, null=True, blank=True, on_delete=models.PROTECT, related_name="ledger_journal")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    posted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "reference"], name="uniq_journal_reference_per_org")]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = LedgerJournal.objects.filter(pk=self.pk).first()
            if previous and previous.status == self.Status.POSTED:
                raise ValueError("Posted journals are immutable.")
            if previous and previous.status == self.Status.DRAFT and self.status == self.Status.POSTED:
                raise ValueError("Use the journal posting service to post a draft.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Journals cannot be deleted; use a reversal journal.")


class ImmutableLedgerEntryQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValueError("Ledger entries are immutable; post a reversal journal.")

    def delete(self):
        raise ValueError("Ledger entries cannot be deleted; post a reversal journal.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("Ledger entries are immutable; post a reversal journal.")

    def bulk_create(self, objs, **kwargs):
        entries = list(objs)
        if any(
            entry.journal_id and LedgerJournal.objects.filter(
                pk=entry.journal_id, status=LedgerJournal.Status.POSTED
            ).exists()
            for entry in entries
        ):
            raise ValueError("Cannot add entries to a posted journal.")
        return super().bulk_create(entries, **kwargs)


class ImmutableLedgerEntryManager(models.Manager.from_queryset(ImmutableLedgerEntryQuerySet)):
    pass


class LedgerEntry(models.Model):
    objects = ImmutableLedgerEntryManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    journal = models.ForeignKey(LedgerJournal, on_delete=models.PROTECT, related_name="entries")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="ledger_entries")
    account_code = models.CharField(max_length=40)
    currency = models.ForeignKey(Currency, on_delete=models.PROTECT)
    debit = models.DecimalField(max_digits=24, decimal_places=8, default=0, validators=[MinValueValidator(0)])
    credit = models.DecimalField(max_digits=24, decimal_places=8, default=0, validators=[MinValueValidator(0)])
    memo = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=(Q(debit__gt=0, credit=0) | Q(credit__gt=0, debit=0)), name="ledger_entry_one_side_only"),
        ]
        indexes = [models.Index(fields=["branch", "currency", "created_at"]), models.Index(fields=["account_code", "currency"])]

    def save(self, *args, **kwargs):
        if self.pk and LedgerEntry.objects.filter(pk=self.pk).exists():
            raise ValueError("Posted ledger entries are immutable; use a reversal journal.")
        if self.journal_id and self.journal.status == LedgerJournal.Status.POSTED:
            raise ValueError("Cannot add entries to a posted journal.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Ledger entries cannot be deleted; use a reversal journal.")



class CashCountSession(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="cash_count_sessions")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="cash_count_sessions")
    cashbox = models.ForeignKey(Cashbox, on_delete=models.PROTECT, related_name="count_sessions")
    reference = models.CharField(max_length=60, unique=True)
    book_balance = models.DecimalField(max_digits=24, decimal_places=8)
    counted_balance = models.DecimalField(max_digits=24, decimal_places=8)
    difference = models.DecimalField(max_digits=24, decimal_places=8)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    note = models.CharField(max_length=250, blank=True)
    counted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cash_counts_created")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cash_counts_approved")
    journal = models.OneToOneField("LedgerJournal", null=True, blank=True, on_delete=models.PROTECT, related_name="cash_count")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(counted_balance__gte=0), name="cash_count_nonnegative"),
            models.CheckConstraint(condition=Q(difference=models.F("counted_balance") - models.F("book_balance")), name="cash_count_difference_matches"),
        ]
        indexes = [models.Index(fields=["organization", "branch", "status", "created_at"])]

    def save(self, *args, **kwargs):
        if self.pk and CashCountSession.objects.filter(pk=self.pk).exists():
            raise ValueError("Cash count sessions are immutable; use the approval workflow.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Cash count sessions cannot be deleted.")



class CashboxShiftQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValueError("Cashbox shifts must use the controlled closing and approval workflow.")

    def delete(self):
        raise ValueError("Cashbox shifts cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("Cashbox shifts must use the controlled closing and approval workflow.")

    def bulk_create(self, objs, **kwargs):
        raise ValueError("Create cashbox shifts through the shift opening workflow.")

    def approve_pending(self, *, approver, closed_at, journal):
        pending = self.filter(status="pending_approval")
        return models.QuerySet.update(
            pending, status="closed", approved_by=approver, closed_at=closed_at, journal=journal
        )


class CashboxShiftManager(models.Manager.from_queryset(CashboxShiftQuerySet)):
    pass


class CashboxShift(models.Model):
    objects = CashboxShiftManager()

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        PENDING_APPROVAL = "pending_approval", "Pending approval"
        CLOSED = "closed", "Closed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="cashbox_shifts")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="cashbox_shifts")
    cashbox = models.ForeignKey(Cashbox, on_delete=models.PROTECT, related_name="shifts")
    reference = models.CharField(max_length=60, unique=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    opening_balance = models.DecimalField(max_digits=24, decimal_places=8)
    expected_closing_balance = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    counted_balance = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    difference = models.DecimalField(max_digits=24, decimal_places=8, null=True, blank=True)
    note = models.CharField(max_length=250, blank=True)
    close_note = models.CharField(max_length=250, blank=True)
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cashbox_shifts_opened")
    close_requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cashbox_shifts_submitted")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cashbox_shifts_approved")
    opened_at = models.DateTimeField(auto_now_add=True)
    close_requested_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    journal = models.OneToOneField("LedgerJournal", null=True, blank=True, on_delete=models.PROTECT, related_name="cashbox_shift")

    class Meta:
        ordering = ["-opened_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["cashbox"], condition=Q(status__in=["open", "pending_approval"]),
                name="uniq_active_shift_per_cashbox",
            ),
            models.CheckConstraint(
                condition=Q(counted_balance__isnull=True) | Q(counted_balance__gte=0),
                name="cash_shift_count_nonnegative",
            ),
            models.CheckConstraint(
                condition=(
                    Q(status="open", expected_closing_balance__isnull=True, counted_balance__isnull=True,
                      difference__isnull=True, close_requested_by__isnull=True, close_requested_at__isnull=True,
                      approved_by__isnull=True, closed_at__isnull=True)
                    | Q(status="pending_approval", expected_closing_balance__isnull=False,
                        counted_balance__isnull=False, difference__isnull=False,
                        close_requested_by=models.F("opened_by"), close_requested_at__isnull=False,
                        approved_by__isnull=True, closed_at__isnull=True)
                    | Q(status="closed", expected_closing_balance__isnull=False,
                        counted_balance__isnull=False, difference__isnull=False,
                        close_requested_by=models.F("opened_by"), close_requested_at__isnull=False,
                        approved_by__isnull=False, closed_at__isnull=False)
                ),
                name="cash_shift_state_valid",
            ),
            models.CheckConstraint(
                condition=(
                    Q(expected_closing_balance__isnull=True, counted_balance__isnull=True, difference__isnull=True)
                    | Q(difference=models.F("counted_balance") - models.F("expected_closing_balance"))
                ),
                name="cash_shift_difference_valid",
            ),
        ]
        indexes = [models.Index(fields=["organization", "branch", "status", "opened_at"])]

    def save(self, *args, **kwargs):
        if self.pk:
            previous = CashboxShift.objects.filter(pk=self.pk).first()
            if previous:
                if previous.status != self.Status.OPEN or self.status != self.Status.PENDING_APPROVAL:
                    raise ValueError("Cashbox shifts can only transition from open to pending approval through save().")
                mutable = {
                    "status", "expected_closing_balance", "counted_balance", "difference",
                    "close_note", "close_requested_by_id", "close_requested_at",
                }
                for field in self._meta.concrete_fields:
                    if field.attname not in mutable and getattr(self, field.attname) != getattr(previous, field.attname):
                        raise ValueError("Cashbox shift opening details are immutable.")
                if self.close_requested_by_id != self.opened_by_id:
                    raise ValueError("Only the shift opener may submit its closing count.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Cashbox shifts cannot be deleted.")


class ImmutableAuditEventQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValueError("Audit events are append-only.")

    def delete(self):
        raise ValueError("Audit events cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("Audit events are append-only.")

    def bulk_create(self, objs, **kwargs):
        raise ValueError("Create audit events through the audit service.")


class ImmutableAuditEventManager(models.Manager.from_queryset(ImmutableAuditEventQuerySet)):
    pass


class AuditEvent(models.Model):
    objects = ImmutableAuditEventManager()

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="audit_events")
    branch = models.ForeignKey("branches.Branch", null=True, blank=True, on_delete=models.PROTECT, related_name="audit_events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    sequence = models.PositiveBigIntegerField()
    action = models.CharField(max_length=80)
    entity_type = models.CharField(max_length=80)
    entity_id = models.CharField(max_length=80)
    payload = models.JSONField(default=dict, blank=True)
    previous_hash = models.CharField(max_length=64, blank=True)
    event_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sequence"]
        constraints = [models.UniqueConstraint(fields=["organization", "sequence"], name="uniq_audit_sequence_per_org")]
        indexes = [models.Index(fields=["organization", "created_at"]), models.Index(fields=["organization", "entity_type", "entity_id"])]

    def save(self, *args, **kwargs):
        if self.pk and AuditEvent.objects.filter(pk=self.pk).exists():
            raise ValueError("Audit events are append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Audit events cannot be deleted.")


class CashVoucherQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValueError("Cash vouchers must use the approval workflow.")

    def delete(self):
        raise ValueError("Cash vouchers cannot be deleted.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise ValueError("Cash vouchers must use the approval workflow.")

    def bulk_create(self, objs, **kwargs):
        raise ValueError("Create cash vouchers through the API.")

    def post_pending(self, *, approver, approved_at, journal):
        return models.QuerySet.update(
            self.filter(status="pending"), status="posted",
            approved_by=approver, approved_at=approved_at, journal=journal,
        )


class CashVoucherManager(models.Manager.from_queryset(CashVoucherQuerySet)):
    pass


class CashVoucher(models.Model):
    objects = CashVoucherManager()

    class Kind(models.TextChoices):
        EXPENSE = "expense", "Expense"
        INCOME = "income", "Income"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        POSTED = "posted", "Posted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey("organizations.Organization", on_delete=models.PROTECT, related_name="cash_vouchers")
    branch = models.ForeignKey("branches.Branch", on_delete=models.PROTECT, related_name="cash_vouchers")
    cashbox = models.ForeignKey(Cashbox, on_delete=models.PROTECT, related_name="vouchers")
    reference = models.CharField(max_length=60, unique=True)
    kind = models.CharField(max_length=12, choices=Kind.choices)
    category_code = models.CharField(max_length=40)
    description = models.CharField(max_length=250)
    amount = models.DecimalField(max_digits=24, decimal_places=8)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="cash_vouchers_created")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="cash_vouchers_approved")
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    journal = models.OneToOneField("LedgerJournal", null=True, blank=True, on_delete=models.PROTECT, related_name="cash_voucher")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="cash_voucher_amount_positive"),
            models.CheckConstraint(
                condition=(
                    Q(status="pending", approved_by__isnull=True, approved_at__isnull=True, journal__isnull=True)
                    | Q(status="posted", approved_by__isnull=False, approved_at__isnull=False, journal__isnull=False)
                ),
                name="cash_voucher_state_valid",
            ),
        ]
        indexes = [models.Index(fields=["organization", "branch", "status", "created_at"])]

    def save(self, *args, **kwargs):
        if self.pk and CashVoucher.objects.filter(pk=self.pk).exists():
            raise ValueError("Cash vouchers are immutable; use the approval workflow.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Cash vouchers cannot be deleted.")
