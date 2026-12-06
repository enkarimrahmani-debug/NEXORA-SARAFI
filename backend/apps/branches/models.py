import uuid
from django.db import models
from apps.organizations.models import Organization

class Branch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.PROTECT, related_name="branches")
    name = models.CharField(max_length=160)
    code = models.CharField(max_length=30)
    address = models.TextField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "code"], name="uniq_branch_code_per_org"),
        ]
        indexes = [models.Index(fields=["organization", "is_active"])]

    def __str__(self):
        return f"{self.organization.name} - {self.name}"


class UserBranchAccess(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey(
        "organizations.OrganizationMembership", on_delete=models.CASCADE, related_name="branch_access"
    )
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT, related_name="user_access")
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["membership", "branch"], name="uniq_membership_branch_access"),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.membership_id and self.branch_id:
            if self.membership.organization_id != self.branch.organization_id:
                raise ValidationError("Branch and membership must belong to the same organization.")

    def __str__(self):
        return f"{self.membership_id} -> {self.branch_id}"
