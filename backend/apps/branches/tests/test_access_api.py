from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.branches.models import Branch, UserBranchAccess
from apps.organizations.models import Organization, OrganizationMembership


class MemberBranchAssignmentAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="branch-owner", password="test-pass-123")
        self.member = User.objects.create_user(username="branch-member", password="test-pass-123")
        self.org = Organization.objects.create(name="Branch API Exchange", slug="branch-api-exchange", status="active")
        self.foreign_org = Organization.objects.create(name="Foreign Exchange", slug="foreign-exchange", status="active")
        self.owner_membership = OrganizationMembership.objects.create(
            organization=self.org, user=self.owner, status="active", is_primary_admin=True
        )
        self.member_membership = OrganizationMembership.objects.create(
            organization=self.org, user=self.member, status="active"
        )
        self.branch_a = Branch.objects.create(organization=self.org, name="A", code="A")
        self.branch_b = Branch.objects.create(organization=self.org, name="B", code="B")
        self.foreign_branch = Branch.objects.create(organization=self.foreign_org, name="Foreign", code="F")
        self.client = APIClient()

    def test_primary_admin_can_replace_member_branch_access(self):
        self.client.force_authenticate(self.owner)
        response = self.client.put(
            f"/api/organizations/{self.org.id}/members/{self.member_membership.id}/branches/",
            {"branch_ids": [str(self.branch_a.id), str(self.branch_b.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UserBranchAccess.objects.filter(membership=self.member_membership).count(), 2)

    def test_foreign_branch_is_rejected(self):
        self.client.force_authenticate(self.owner)
        response = self.client.put(
            f"/api/organizations/{self.org.id}/members/{self.member_membership.id}/branches/",
            {"branch_ids": [str(self.foreign_branch.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(UserBranchAccess.objects.filter(membership=self.member_membership).exists())

    def test_non_admin_without_staff_permission_is_denied(self):
        self.client.force_authenticate(self.member)
        response = self.client.put(
            f"/api/organizations/{self.org.id}/members/{self.member_membership.id}/branches/",
            {"branch_ids": [str(self.branch_a.id)]},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
