import django.core.validators
import django.db.models.deletion
import django.utils.timezone
import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("remittances", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="remittance",
            name="payout_method",
            field=models.CharField(
                choices=[("cashbox", "Branch cashbox"), ("agent", "Agent payout")],
                default="cashbox",
                max_length=10,
            ),
        ),
        migrations.CreateModel(
            name="AgentSettlement",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("reference", models.CharField(max_length=50)),
                ("amount", models.DecimalField(decimal_places=8, max_digits=24, validators=[django.core.validators.MinValueValidator(0)])),
                ("status", models.CharField(choices=[("pending", "Pending approval"), ("posted", "Posted")], default="pending", max_length=10)),
                ("note", models.CharField(blank=True, max_length=250)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("agent", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="settlements", to="remittances.agent")),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_agent_settlements", to=settings.AUTH_USER_MODEL)),
                ("branch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="agent_settlements", to="branches.branch")),
                ("cashbox", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="agent_settlements", to="finance.cashbox")),
                ("created_by", models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_agent_settlements", to=settings.AUTH_USER_MODEL)),
                ("currency", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to="finance.currency")),
                ("organization", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="agent_settlements", to="organizations.organization")),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["organization", "status", "created_at"], name="agent_settle_org_status_idx"),
                    models.Index(fields=["branch", "status"], name="agent_settle_branch_status_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=("organization", "reference"), name="uniq_agent_settlement_ref_org"),
                    models.CheckConstraint(condition=models.Q(("amount__gt", 0)), name="agent_settlement_amount_positive"),
                ],
            },
        ),
    ]
