import uuid

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q


class Agent(models.Model):
    """A settlement counterparty belonging to exactly one exchange organization."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="agents"
    )
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="agents"
    )
    code = models.CharField(max_length=30)
    name = models.CharField(max_length=180)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="uniq_agent_code_per_org"),
        ]
        indexes = [models.Index(fields=["organization", "branch", "is_active"], name="remit_agent_org_br_active_idx")]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.branch_id and self.organization_id and self.branch.organization_id != self.organization_id:
            raise ValidationError("Agent branch must belong to its organization.")

    def delete(self, *args, **kwargs):
        raise ValueError("Agents with operational history cannot be deleted; deactivate them instead.")


class Remittance(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending approval"
        APPROVED = "approved", "Approved"
        PAID = "paid", "Paid"
        CANCELLED = "cancelled", "Cancelled"

    class PayoutMethod(models.TextChoices):
        CASHBOX = "cashbox", "Branch cashbox"
        AGENT = "agent", "Agent payout"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="remittances"
    )
    reference = models.CharField(max_length=50)
    origin_branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="outgoing_remittances"
    )
    destination_branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="incoming_remittances"
    )
    agent = models.ForeignKey(
        Agent, null=True, blank=True, on_delete=models.PROTECT, related_name="remittances"
    )
    customer = models.ForeignKey(
        "finance.Customer", null=True, blank=True, on_delete=models.PROTECT, related_name="remittances"
    )
    sender_name = models.CharField(max_length=180)
    receiver_name = models.CharField(max_length=180)
    receiver_phone = models.CharField(max_length=40, blank=True)
    currency = models.ForeignKey("finance.Currency", on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=24, decimal_places=8, validators=[MinValueValidator(0)])
    source_cashbox = models.ForeignKey(
        "finance.Cashbox", on_delete=models.PROTECT, related_name="remittances_funded"
    )
    payout_cashbox = models.ForeignKey(
        "finance.Cashbox", null=True, blank=True, on_delete=models.PROTECT,
        related_name="remittances_paid",
    )
    payout_method = models.CharField(max_length=10, choices=PayoutMethod.choices, default=PayoutMethod.CASHBOX)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    note = models.CharField(max_length=250, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="created_remittances",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="approved_remittances",
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="paid_remittances",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "reference"], name="uniq_remittance_ref_per_org"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="remittance_amount_positive"),
        ]
        indexes = [
            models.Index(fields=["organization", "status", "created_at"], name="remit_org_status_created_idx"),
            models.Index(fields=["origin_branch", "status"], name="remit_origin_status_idx"),
            models.Index(fields=["destination_branch", "status"], name="remit_dest_status_idx"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.origin_branch_id and self.organization_id and self.origin_branch.organization_id != self.organization_id:
            raise ValidationError("Origin branch must belong to the remittance organization.")
        if self.destination_branch_id and self.organization_id and self.destination_branch.organization_id != self.organization_id:
            raise ValidationError("Destination branch must belong to the remittance organization.")
        if self.agent_id and self.agent.organization_id != self.organization_id:
            raise ValidationError("Agent must belong to the remittance organization.")
        if self.customer_id and self.customer.organization_id != self.organization_id:
            raise ValidationError("Customer must belong to the remittance organization.")
        for box in (self.source_cashbox, self.payout_cashbox):
            if box and box.organization_id != self.organization_id:
                raise ValidationError("Cashbox must belong to the remittance organization.")
        if self.source_cashbox_id and self.source_cashbox.currency_id != self.currency_id:
            raise ValidationError("Source cashbox currency must match remittance currency.")
        if self.payout_cashbox_id and self.payout_cashbox.currency_id != self.currency_id:
            raise ValidationError("Payout cashbox currency must match remittance currency.")
        if self.payout_method == self.PayoutMethod.AGENT and not self.agent_id:
            raise ValidationError("An agent is required for agent payout.")

    def save(self, *args, **kwargs):
        if self.pk:
            previous = Remittance.objects.filter(pk=self.pk).first()
            if previous and previous.status in (self.Status.APPROVED, self.Status.PAID, self.Status.CANCELLED):
                raise ValueError("Approved remittances are immutable; use the permitted workflow.")
            if previous and previous.status != self.status:
                raise ValueError("Use the remittance workflow to change status.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Remittances cannot be deleted; use the cancellation workflow.")

class AgentSettlement(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending approval"
        POSTED = "posted", "Posted"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(
        "organizations.Organization", on_delete=models.PROTECT, related_name="agent_settlements"
    )
    reference = models.CharField(max_length=50)
    branch = models.ForeignKey(
        "branches.Branch", on_delete=models.PROTECT, related_name="agent_settlements"
    )
    agent = models.ForeignKey(Agent, on_delete=models.PROTECT, related_name="settlements")
    currency = models.ForeignKey("finance.Currency", on_delete=models.PROTECT)
    amount = models.DecimalField(max_digits=24, decimal_places=8, validators=[MinValueValidator(0)])
    cashbox = models.ForeignKey(
        "finance.Cashbox", on_delete=models.PROTECT, related_name="agent_settlements"
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    note = models.CharField(max_length=250, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
        related_name="created_agent_settlements",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
        related_name="approved_agent_settlements",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "reference"], name="uniq_agent_settlement_ref_org"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="agent_settlement_amount_positive"),
        ]
        indexes = [
            models.Index(fields=["organization", "status", "created_at"], name="agent_settle_org_status_idx"),
            models.Index(fields=["branch", "status"], name="agent_settle_branch_status_idx"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.branch_id and self.organization_id and self.branch.organization_id != self.organization_id:
            raise ValidationError("Settlement branch must belong to its organization.")
        if self.agent_id and (self.agent.organization_id != self.organization_id or self.agent.branch_id != self.branch_id):
            raise ValidationError("Settlement agent must belong to the same organization and branch.")
        if self.cashbox_id and (
            self.cashbox.organization_id != self.organization_id
            or self.cashbox.branch_id != self.branch_id
            or self.cashbox.currency_id != self.currency_id
        ):
            raise ValidationError("Settlement cashbox must match its organization, branch and currency.")

    def save(self, *args, **kwargs):
        if self.pk:
            previous = AgentSettlement.objects.filter(pk=self.pk).first()
            if previous and previous.status == self.Status.POSTED:
                raise ValueError("Posted agent settlements are immutable.")
            if previous and previous.status != self.status:
                raise ValueError("Use the settlement approval workflow to change status.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValueError("Agent settlements cannot be deleted.")
