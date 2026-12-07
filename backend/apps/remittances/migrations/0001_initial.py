# Generated for the remittance and agent settlement foundation.
import uuid

import django.core.validators
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("branches", "0001_initial"),
        ("finance", "0001_initial"),
        ("organizations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Agent",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("code", models.CharField(max_length=30)),
                ("name", models.CharField(max_length=180)),
                ("phone", models.CharField(blank=True, max_length=40)),
                ("address", models.TextField(blank=True)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="agents", to="branches.branch")),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="agents", to="organizations.organization")),
            ],
            options={
                "ordering": ["name"],
                "indexes": [models.Index(fields=["organization", "branch", "is_active"], name="remit_agent_org_br_active_idx")],
                "constraints": [models.UniqueConstraint(fields=("organization", "code"), name="uniq_agent_code_per_org")],
            },
        ),
        migrations.CreateModel(
            name="Remittance",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("reference", models.CharField(max_length=50)),
                ("sender_name", models.CharField(max_length=180)),
                ("receiver_name", models.CharField(max_length=180)),
                ("receiver_phone", models.CharField(blank=True, max_length=40)),
                ("amount", models.DecimalField(decimal_places=8, max_digits=24, validators=[django.core.validators.MinValueValidator(0)])),
                ("status", models.CharField(choices=[("draft", "Draft"), ("pending", "Pending approval"), ("approved", "Approved"), ("paid", "Paid"), ("cancelled", "Cancelled")], default="draft", max_length=12)),
                ("note", models.CharField(blank=True, max_length=250)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("paid_at", models.DateTimeField(blank=True, null=True)),
                ("agent", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="remittances", to="remittances.agent")),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_remittances", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_remittances", to=settings.AUTH_USER_MODEL)),
                ("customer", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="remittances", to="finance.customer")),
                ("currency", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="finance.currency")),
                ("destination_branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="incoming_remittances", to="branches.branch")),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="remittances", to="organizations.organization")),
                ("origin_branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="outgoing_remittances", to="branches.branch")),
                ("paid_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="paid_remittances", to=settings.AUTH_USER_MODEL)),
                ("payout_cashbox", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="remittances_paid", to="finance.cashbox")),
                ("source_cashbox", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="remittances_funded", to="finance.cashbox")),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["organization", "status", "created_at"], name="remit_org_status_created_idx"),
                    models.Index(fields=["origin_branch", "status"], name="remit_origin_status_idx"),
                    models.Index(fields=["destination_branch", "status"], name="remit_dest_status_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=("organization", "reference"), name="uniq_remittance_ref_per_org"),
                    models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="remittance_amount_positive"),
                ],
            },
        ),
    ]
