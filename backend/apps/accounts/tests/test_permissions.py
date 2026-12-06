from django.contrib.auth import get_user_model
from django.test import TestCase

from apps.accounts.models import MembershipRole, Permission, Role, RolePermission
from apps.accounts.permissions import (
    PERMISSION_CATALOG, can_access_branch, effective_permission_codes, has_permission,
)
from apps.branches.models import Branch, UserBranchAccess
from apps.organizations.models import Organization, OrganizationMembership


class RolePermissionServiceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username="owner", password="test-pass-123")
        self.cashier = User.objects.create_user(username="cashier", password="test-pass-123")
        self.other = User.objects.create_user(username="other", password="test-pass-123")
        self.org = Organization.objects.create(name="Exchange", slug="exchange", status="active")
        self.org2 = Organization.objects.create(name="Other Exchange", slug="other-exchange", status="active")
        self.admin_member = OrganizationMembership.objects.create(
            organization=self.org, user=self.admin, status="active", is_primary_admin=True
        )
        self.cashier_member = OrganizationMembership.objects.create(
            organization=self.org, user=self.cashier, status="active"
        )
        self.branch = Branch.objects.create(organization=self.org, name="Central", code="CEN")
        self.other_branch = Branch.objects.create(organization=self.org2, name="Other", code="OTH")
        UserBranchAccess.objects.create(membership=self.cashier_member, branch=self.branch)

    def test_primary_admin_has_catalog_permissions(self):
        self.assertEqual(effective_permission_codes(self.admin_member), set(PERMISSION_CATALOG))

    def test_role_permissions_are_tenant_scoped(self):
        role = Role.objects.create(organization=self.org, name="Cashier", code="cashier")
        permission = Permission.objects.create(code="transactions.create", description="Create trades")
        RolePermission.objects.create(role=role, permission=permission)
        MembershipRole.objects.create(membership=self.cashier_member, role=role)
        self.assertTrue(has_permission(self.cashier, self.org.id, "transactions.create"))
        self.assertFalse(has_permission(self.cashier, self.org.id, "accounting.post"))
        self.assertFalse(has_permission(self.other, self.org.id, "transactions.create"))

    def test_suspended_membership_has_no_permissions(self):
        self.cashier_member.status = OrganizationMembership.Status.SUSPENDED
        self.cashier_member.save()
        self.assertFalse(has_permission(self.cashier, self.org.id, "transactions.view"))

    def test_branch_access_is_limited_to_assigned_branch(self):
        self.assertTrue(can_access_branch(self.cashier_member, self.branch))
        self.assertFalse(can_access_branch(self.cashier_member, self.other_branch))
        self.assertFalse(can_access_branch(None, self.branch))

    def test_primary_admin_can_access_any_branch_in_own_org_only(self):
        self.assertTrue(can_access_branch(self.admin_member, self.branch))
        self.assertFalse(can_access_branch(self.admin_member, self.other_branch))
