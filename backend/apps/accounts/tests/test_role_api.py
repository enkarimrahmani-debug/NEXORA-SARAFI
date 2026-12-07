from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.models import MembershipRole, Role
from apps.branches.models import Branch
from apps.organizations.models import Organization, OrganizationMembership


class OrganizationRoleAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username="owner-api", password="test-pass-123")
        self.staff = User.objects.create_user(username="staff-api", password="test-pass-123")
        self.org = Organization.objects.create(name="API Exchange", slug="api-exchange", status="active")
        self.other_org = Organization.objects.create(name="Other API Exchange", slug="other-api-exchange", status="active")
        self.owner_membership = OrganizationMembership.objects.create(
            organization=self.org, user=self.owner, status="active", is_primary_admin=True
        )
        self.staff_membership = OrganizationMembership.objects.create(
            organization=self.org, user=self.staff, status="active"
        )
        self.role = Role.objects.create(organization=self.org, name="Cashier", code="cashier")
        self.client = APIClient()

    def test_primary_admin_can_create_tenant_role(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/roles/",
            {"name": "Accountant", "code": "accountant", "permissions": ["accounting.view", "accounting.post"]},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["permissions"], ["accounting.post", "accounting.view"])

    def test_member_cannot_create_role(self):
        self.client.force_authenticate(self.staff)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/roles/",
            {"name": "Intruder", "code": "intruder", "permissions": []},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_primary_admin_can_assign_role_to_member(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/members/{self.staff_membership.id}/roles/",
            {"role_id": str(self.role.id)},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(MembershipRole.objects.filter(membership=self.staff_membership, role=self.role).exists())

    def test_role_from_another_organization_cannot_be_assigned(self):
        foreign_role = Role.objects.create(organization=self.other_org, name="Foreign", code="foreign")
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/members/{self.staff_membership.id}/roles/",
            {"role_id": str(foreign_role.id)},
            format="json",
        )
        self.assertEqual(response.status_code, 404)


    def test_primary_admin_can_remove_role_from_member(self):
        MembershipRole.objects.create(membership=self.staff_membership, role=self.role)
        self.client.force_authenticate(self.owner)
        response = self.client.delete(
            f"/api/organizations/{self.org.id}/members/{self.staff_membership.id}/roles/",
            {"role_id": str(self.role.id)},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(MembershipRole.objects.filter(membership=self.staff_membership, role=self.role).exists())

    def test_permissions_endpoint_exposes_catalog_for_role_builder(self):
        self.client.force_authenticate(self.owner)
        response = self.client.get(f"/api/me/permissions/?organization_id={self.org.id}")
        self.assertEqual(response.status_code, 200)
        self.assertIn("roles.manage", response.data["permissions"])
        catalog_codes = {item["code"] for item in response.data["catalog"]}
        self.assertIn("transactions.create", catalog_codes)
        self.assertIn("accounting.post", catalog_codes)

    def test_role_creation_rejects_unknown_permission_codes(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/roles/",
            {"name": "Invalid Role", "code": "invalid-role", "permissions": ["system.takeover"]},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["unknown"], ["system.takeover"])
        self.assertFalse(Role.objects.filter(organization=self.org, code="invalid-role").exists())

    def test_role_creation_rejects_duplicate_tenant_code(self):
        self.client.force_authenticate(self.owner)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/roles/",
            {"name": "Duplicate Cashier", "code": "cashier", "permissions": []},
            format="json",
        )
        self.assertEqual(response.status_code, 409)
