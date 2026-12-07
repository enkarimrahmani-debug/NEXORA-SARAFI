from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.branches.models import Branch, UserBranchAccess
from apps.organizations.models import Organization, OrganizationMembership
from apps.accounts.models import Role


class OrganizationContextAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username="orgadmin", password="test-pass-123")
        self.staff = User.objects.create_user(username="branchstaff", password="test-pass-123")
        self.outsider = User.objects.create_user(username="outsider", password="test-pass-123")
        self.org = Organization.objects.create(name="Test Exchange", slug="test-exchange", status="active")
        self.other_org = Organization.objects.create(name="Other Exchange", slug="other-exchange", status="active")
        self.admin_membership = OrganizationMembership.objects.create(
            organization=self.org, user=self.admin, status="active", is_primary_admin=True
        )
        self.staff_membership = OrganizationMembership.objects.create(
            organization=self.org, user=self.staff, status="active", is_primary_admin=False
        )
        self.branch_a = Branch.objects.create(organization=self.org, name="Central", code="CEN")
        self.branch_b = Branch.objects.create(organization=self.org, name="West", code="WST")
        self.other_branch = Branch.objects.create(organization=self.other_org, name="Other", code="OTH")
        UserBranchAccess.objects.create(membership=self.staff_membership, branch=self.branch_a)
        self.client = APIClient()

    def test_primary_admin_sees_all_organization_branches(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(f"/api/organizations/{self.org.id}/branches/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({item["id"] for item in response.data["branches"]}, {
            str(self.branch_a.id), str(self.branch_b.id)
        })

    def test_branch_staff_sees_only_assigned_branch(self):
        self.client.force_authenticate(self.staff)
        response = self.client.get("/api/me/context/")
        self.assertEqual(response.status_code, 200)
        branches = response.data["organizations"][0]["branches"]
        self.assertEqual([item["id"] for item in branches], [str(self.branch_a.id)])

    def test_user_without_membership_is_denied(self):
        self.client.force_authenticate(self.outsider)
        response = self.client.get(f"/api/organizations/{self.org.id}/branches/")
        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_must_authenticate(self):
        response = self.client.get("/api/me/context/")
        self.assertEqual(response.status_code, 403)


    def test_primary_admin_can_add_list_and_suspend_staff_member(self):
        self.client.force_authenticate(self.admin)
        members_url = f"/api/organizations/{self.org.id}/members/"
        created = self.client.post(members_url, {"user_id": self.outsider.id}, format="json")
        self.assertEqual(created.status_code, 201)
        membership_id = created.data["membership_id"]
        listed = self.client.get(members_url)
        self.assertEqual(listed.status_code, 200)
        self.assertTrue(any(item["membership_id"] == membership_id for item in listed.data["members"]))
        suspended = self.client.patch(
            f"/api/organizations/{self.org.id}/members/{membership_id}/status/",
            {"status": "suspended"}, format="json",
        )
        self.assertEqual(suspended.status_code, 200)
        self.assertEqual(suspended.data["status"], "suspended")


    def test_primary_admin_can_create_and_update_branch(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/branches/"
        created = self.client.post(url, {
            "name": "New Branch", "code": "NEW", "address": "Central Street",
        }, format="json")
        self.assertEqual(created.status_code, 201)
        branch_id = created.data["id"]
        updated = self.client.patch(
            f"/api/organizations/{self.org.id}/branches/{branch_id}/",
            {"name": "Updated Branch", "is_active": False}, format="json",
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["name"], "Updated Branch")
        self.assertFalse(updated.data["is_active"])


    def test_user_can_create_organization_and_become_primary_admin(self):
        self.client.force_authenticate(self.outsider)
        response = self.client.post(
            "/api/organizations/",
            {"name": "New Exchange", "slug": "new-exchange"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        context = self.client.get("/api/me/context/")
        self.assertEqual(context.status_code, 200)
        self.assertEqual(context.data["organizations"][0]["name"], "New Exchange")
        self.assertTrue(context.data["organizations"][0]["is_primary_admin"])
        self.assertEqual(len(context.data["organizations"][0]["branches"]), 1)
        created_org_id = response.data["organization_id"]
        self.assertEqual(
            set(Role.objects.filter(organization_id=created_org_id).values_list("code", flat=True)),
            {"branch-manager", "cashier", "accountant", "employee"},
        )


    def test_staff_manager_can_search_existing_unassigned_users(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(
            f"/api/organizations/{self.org.id}/available-users/?q=outsider"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.data["users"]], [self.outsider.id])


    def test_staff_without_staff_permission_cannot_list_or_change_members(self):
        self.client.force_authenticate(self.staff)
        members_url = f"/api/organizations/{self.org.id}/members/"
        listed = self.client.get(members_url)
        self.assertEqual(listed.status_code, 403)
        changed = self.client.patch(
            f"{members_url}{self.admin_membership.id}/status/",
            {"status": "suspended"}, format="json",
        )
        self.assertEqual(changed.status_code, 403)
        self.admin_membership.refresh_from_db()
        self.assertEqual(self.admin_membership.status, "active")

    def test_member_list_never_includes_other_organization_members(self):
        outsider = get_user_model().objects.create_user(username="otherorguser", password="test-pass-123")
        OrganizationMembership.objects.create(
            organization=self.other_org, user=outsider, status="active",
        )
        self.client.force_authenticate(self.admin)
        response = self.client.get(f"/api/organizations/{self.org.id}/members/")
        self.assertEqual(response.status_code, 200)
        returned_user_ids = {item["user_id"] for item in response.data["members"]}
        self.assertNotIn(outsider.id, returned_user_ids)
        self.assertEqual(returned_user_ids, {self.admin.id, self.staff.id})
