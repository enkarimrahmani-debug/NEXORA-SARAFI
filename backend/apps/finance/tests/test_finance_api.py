from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from apps.organizations.models import Organization, OrganizationMembership
from apps.branches.models import Branch, UserBranchAccess
from apps.accounts.models import Role, Permission, RolePermission, MembershipRole
from apps.finance.models import ExchangeRate
from apps.finance.models import Currency, Customer
from apps.finance.services import post_journal


class FinanceAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username="finance-admin", password="test-pass-123")
        self.other = User.objects.create_user(username="finance-outsider", password="test-pass-123")
        self.org = Organization.objects.create(name="Finance Org", slug="finance-org", status="active")
        self.other_org = Organization.objects.create(name="Other Finance Org", slug="other-finance-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.admin, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Main", code="MAIN")
        self.other_branch = Branch.objects.create(organization=self.other_org, name="Other", code="OTHER")
        self.usd = Currency.objects.create(code="USD", name="US Dollar")
        self.afn = Currency.objects.create(code="AFN", name="Afghan Afghani")
        from apps.finance.models import Cashbox
        self.usd_cashbox = Cashbox.objects.create(organization=self.org, branch=self.branch, code="USD-MAIN", name="USD Main", currency=self.usd)
        self.afn_cashbox = Cashbox.objects.create(organization=self.org, branch=self.branch, code="AFN-MAIN", name="AFN Main", currency=self.afn)
        post_journal(
            organization=self.org, branch=self.branch, reference="OPEN-AFN-API",
            lines=[
                {"account_code": f"CASHBOX:{self.afn_cashbox.id}", "currency": self.afn, "debit": "1000", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.afn, "debit": "0", "credit": "1000"},
            ],
        )
        self.client = APIClient()

    def test_internal_cashbox_transfer_posts_balanced_journal_and_audit(self):
        from apps.finance.models import Cashbox, LedgerJournal, LedgerEntry
        destination = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="USD-SECOND",
            name="USD Secondary", currency=self.usd,
        )
        post_journal(
            organization=self.org, branch=self.branch, reference="OPEN-USD-TRANSFER",
            lines=[
                {"account_code": f"CASHBOX:{self.usd_cashbox.id}", "currency": self.usd, "debit": "250", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.usd, "debit": "0", "credit": "250"},
            ],
        )
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/",
            {"from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(destination.id),
             "amount": "75", "description": "Branch drawer balancing"}, format="json",
        )
        self.assertEqual(response.status_code, 201)
        journal = LedgerJournal.objects.get(pk=response.data["journal_id"])
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        entries = list(journal.entries.order_by("debit"))
        self.assertEqual(len(entries), 2)
        self.assertEqual(sum((entry.debit for entry in entries), start=0), 75)
        self.assertEqual(sum((entry.credit for entry in entries), start=0), 75)
        balances = self.client.get(f"/api/organizations/{self.org.id}/cashboxes/balances/")
        by_id = {item["cashbox_id"]: item for item in balances.data["cashboxes"]}
        self.assertEqual(by_id[str(self.usd_cashbox.id)]["balance"], "175.00000000")
        self.assertEqual(by_id[str(destination.id)]["balance"], "75.00000000")
        audit = self.client.get(f"/api/organizations/{self.org.id}/audit-events/")
        self.assertTrue(audit.data["integrity"]["valid"])
        self.assertEqual(audit.data["events"][0]["action"], "cashbox.internal_transfer")

    def test_internal_cashbox_transfer_rejects_malformed_cashbox_ids(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/",
            {"from_cashbox_id": "not-a-uuid", "to_cashbox_id": str(self.afn_cashbox.id), "amount": "1"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_internal_cashbox_transfer_rejects_insufficient_balance(self):
        from apps.finance.models import Cashbox, LedgerJournal
        destination = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="USD-EMPTY",
            name="USD Empty", currency=self.usd,
        )
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/",
            {"from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(destination.id),
             "amount": "1"}, format="json",
        )
        self.assertEqual(response.status_code, 409)
        self.assertFalse(LedgerJournal.objects.filter(reference__startswith="CB-TRANSFER-").exists())

    def test_internal_cashbox_transfer_rejects_cross_currency_and_cross_branch(self):
        from apps.finance.models import Cashbox
        afn_box = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="AFN-SECOND",
            name="AFN Secondary", currency=self.afn,
        )
        other_branch_box = Cashbox.objects.create(
            organization=self.org, branch=Branch.objects.create(
                organization=self.org, name="Second", code="SECOND",
            ), code="USD-OTHER-BRANCH", name="USD Other Branch", currency=self.usd,
        )
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/"
        cross_currency = self.client.post(url, {
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(afn_box.id), "amount": "1",
        }, format="json")
        self.assertEqual(cross_currency.status_code, 400)
        cross_branch = self.client.post(url, {
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(other_branch_box.id), "amount": "1",
        }, format="json")
        self.assertEqual(cross_branch.status_code, 400)

    def test_internal_cashbox_transfer_cannot_access_another_organization_cashbox(self):
        from apps.finance.models import Cashbox
        foreign_box = Cashbox.objects.create(
            organization=self.other_org, branch=self.other_branch, code="FOREIGN-USD",
            name="Foreign USD", currency=self.usd,
        )
        self.client.force_authenticate(self.admin)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/",
            {"from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(foreign_box.id),
             "amount": "1"}, format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_primary_admin_can_create_and_list_customer(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/customers/"
        created = self.client.post(url, {"customer_no": "C-001", "full_name": "Test Customer"}, format="json")
        self.assertEqual(created.status_code, 201)
        listed = self.client.get(url)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data["customers"]), 1)

    def test_customer_records_are_tenant_isolated(self):
        Customer.objects.create(organization=self.other_org, customer_no="X-001", full_name="Other Customer")
        self.client.force_authenticate(self.admin)
        response = self.client.get(f"/api/organizations/{self.org.id}/customers/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["customers"], [])

    def test_transaction_is_created_as_draft_only(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/transactions/"
        response = self.client.post(url, {
            "branch_id": str(self.branch.id), "reference": "TX-001", "kind": "buy",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "10", "rate": "70", "to_amount": "700",
        }, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["status"], "draft")
        from apps.finance.models import ExchangeTransaction
        saved = ExchangeTransaction.objects.get(pk=response.data["id"])
        self.assertEqual(saved.from_cashbox_id, self.usd_cashbox.id)
        self.assertEqual(saved.to_cashbox_id, self.afn_cashbox.id)

    def test_transaction_rejects_unknown_fields_and_invalid_reference(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/transactions/"
        payload = {
            "branch_id": str(self.branch.id), "reference": "TX-STRICT-1", "kind": "buy",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "10", "rate": "70", "to_amount": "700",
        }
        unknown = self.client.post(url, {**payload, "status": "posted"}, format="json")
        self.assertEqual(unknown.status_code, 400)
        too_long = self.client.post(url, {**payload, "reference": "X" * 51}, format="json")
        self.assertEqual(too_long.status_code, 400)
        non_text = self.client.post(url, {**payload, "reference": 123}, format="json")
        self.assertEqual(non_text.status_code, 400)

    def test_transaction_rejects_malformed_branch_and_cashbox_ids(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/transactions/"
        payload = {
            "branch_id": "not-a-uuid", "reference": "TX-BAD-ID", "kind": "buy",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "10", "rate": "70", "to_amount": "700",
        }
        bad_branch = self.client.post(url, payload, format="json")
        self.assertEqual(bad_branch.status_code, 400)
        payload["branch_id"] = str(self.branch.id)
        payload["from_cashbox_id"] = "not-a-uuid"
        bad_cashbox = self.client.post(url, payload, format="json")
        self.assertEqual(bad_cashbox.status_code, 400)

    def test_transaction_rejects_malformed_customer_id_without_server_error(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/transactions/"
        response = self.client.post(url, {
            "branch_id": str(self.branch.id), "reference": "TX-BAD-CUSTOMER", "kind": "buy",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "customer_id": "not-a-uuid", "from_amount": "10", "rate": "70", "to_amount": "700",
        }, format="json")
        self.assertEqual(response.status_code, 404)

    def test_foreign_branch_cannot_be_used_for_cashbox(self):
        self.client.force_authenticate(self.admin)
        response = self.client.post(f"/api/organizations/{self.org.id}/cashboxes/", {
            "branch_id": str(self.other_branch.id), "code": "CASH-1",
            "name": "Foreign Cashbox", "currency": "USD",
        }, format="json")
        self.assertEqual(response.status_code, 400)


    def test_transaction_post_reverse_and_cashbox_balance_flow(self):
        self.client.force_authenticate(self.admin)
        base = f"/api/organizations/{self.org.id}"
        created = self.client.post(f"{base}/transactions/", {
            "branch_id": str(self.branch.id), "reference": "TX-FLOW-1", "kind": "exchange",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "10", "rate": "70", "to_amount": "700",
        }, format="json")
        self.assertEqual(created.status_code, 201, created.data)
        transaction_id = created.data["id"]

        posted = self.client.post(
            f"{base}/transactions/{transaction_id}/action/",
            {"action": "post"}, format="json",
        )
        self.assertEqual(posted.status_code, 200)
        self.assertEqual(posted.data["status"], "posted")
        import uuid
        from apps.finance.models import ExchangeTransaction
        posted_record = ExchangeTransaction.objects.get(pk=transaction_id)
        posted_record.reversed_transaction_id = uuid.uuid4()
        with self.assertRaises(ValueError):
            posted_record.save()

        balances = self.client.get(f"{base}/cashboxes/balances/")
        by_id = {item["cashbox_id"]: item for item in balances.data["cashboxes"]}
        self.assertEqual(by_id[str(self.usd_cashbox.id)]["balance"], "10.00000000")
        self.assertEqual(by_id[str(self.afn_cashbox.id)]["balance"], "300.00000000")

        reversed_response = self.client.post(
            f"{base}/transactions/{transaction_id}/action/",
            {"action": "reverse", "reason": "Incorrect customer amount"}, format="json",
        )
        self.assertEqual(reversed_response.status_code, 200)
        self.assertEqual(reversed_response.data["status"], "reversed")

        balances_after = self.client.get(f"{base}/cashboxes/balances/")
        by_id_after = {item["cashbox_id"]: item for item in balances_after.data["cashboxes"]}
        self.assertEqual(by_id_after[str(self.usd_cashbox.id)]["balance"], "0.00000000")
        self.assertEqual(by_id_after[str(self.afn_cashbox.id)]["balance"], "1000.00000000")

        audit = self.client.get(f"{base}/audit-events/")
        self.assertEqual(audit.status_code, 200)
        self.assertTrue(audit.data["integrity"]["valid"])
        self.assertEqual(len(audit.data["events"]), 3)
        self.assertEqual(
            [event["action"] for event in audit.data["events"]],
            [
                "exchange_transaction.reversed",
                "exchange_transaction.posted",
                "exchange_transaction.created",
            ],
        )


    def test_cashbox_opening_balance_can_only_be_recorded_once(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/cashboxes/{self.usd_cashbox.id}/opening-balance/"
        first = self.client.post(url, {"amount": "500"}, format="json")
        self.assertEqual(first.status_code, 201)
        second = self.client.post(url, {"amount": "700"}, format="json")
        self.assertEqual(second.status_code, 409)
        balances = self.client.get(f"/api/organizations/{self.org.id}/cashboxes/balances/")
        by_id = {item["cashbox_id"]: item for item in balances.data["cashboxes"]}
        self.assertEqual(by_id[str(self.usd_cashbox.id)]["balance"], "500.00000000")


    def test_customer_can_be_updated_only_inside_its_organization(self):
        customer = Customer.objects.create(
            organization=self.org, customer_no="C-EDIT", full_name="Before Update",
        )
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/customers/{customer.id}/"
        response = self.client.patch(url, {"full_name": "After Update", "status": "blocked"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["full_name"], "After Update")
        self.assertEqual(response.data["status"], "blocked")
        other_customer = Customer.objects.create(
            organization=self.other_org, customer_no="C-OTHER", full_name="Other Tenant",
        )
        denied = self.client.patch(
            f"/api/organizations/{self.org.id}/customers/{other_customer.id}/",
            {"full_name": "Cross Tenant"}, format="json",
        )
        self.assertEqual(denied.status_code, 404)


    def test_transaction_summary_is_limited_to_organization(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/transactions/"
        self.client.post(url, {
            "branch_id": str(self.branch.id), "reference": "TX-SUM-1", "kind": "buy",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "2", "rate": "70", "to_amount": "140",
        }, format="json")
        report = self.client.get(
            f"/api/organizations/{self.org.id}/reports/transactions/summary/"
        )
        self.assertEqual(report.status_code, 200)
        self.assertEqual(report.data["summary"][0]["count"], 1)


    def test_dashboard_returns_tenant_scoped_summary(self):
        self.client.force_authenticate(self.admin)
        response = self.client.get(f"/api/organizations/{self.org.id}/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["summary"]["transactions_total"], 0)
        self.assertEqual(response.data["summary"]["active_cashboxes"], 2)
        self.assertIn("latest_rates", response.data)


    def test_staff_transaction_must_use_configured_buy_rate(self):
        staff = get_user_model().objects.create_user(username="rate-limited-staff", password="test-pass-123")
        membership = OrganizationMembership.objects.create(
            organization=self.org, user=staff, status="active", is_primary_admin=False,
        )
        UserBranchAccess.objects.create(membership=membership, branch=self.branch)
        role = Role.objects.create(organization=self.org, name="Cashier", code="cashier-rate-test")
        for code in ("transactions.create", "rates.view", "branches.view", "cashboxes.view", "customers.view"):
            permission, _ = Permission.objects.get_or_create(code=code, defaults={"description": code})
            RolePermission.objects.create(role=role, permission=permission)
        MembershipRole.objects.create(membership=membership, role=role)
        ExchangeRate.objects.create(
            organization=self.org, branch=self.branch, base_currency=self.usd,
            quote_currency=self.afn, buy_rate="70", sell_rate="71",
            effective_at="2026-12-06T10:00:00+04:30",
        )
        self.client.force_authenticate(staff)
        url = f"/api/organizations/{self.org.id}/transactions/"
        payload = {
            "branch_id": str(self.branch.id), "reference": "TX-RATE-1", "kind": "buy",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "1", "rate": "71", "to_amount": "71",
        }
        rejected = self.client.post(url, payload, format="json")
        self.assertEqual(rejected.status_code, 400)
        payload["reference"] = "TX-RATE-2"
        payload["rate"] = "70"
        payload["to_amount"] = "70"
        accepted = self.client.post(url, payload, format="json")
        self.assertEqual(accepted.status_code, 201)


    def test_dashboard_includes_cashbox_balances_in_each_currency(self):
        self.client.force_authenticate(self.admin)
        base = f"/api/organizations/{self.org.id}"
        opening = self.client.post(
            f"{base}/cashboxes/{self.usd_cashbox.id}/opening-balance/",
            {"amount": "125.50"}, format="json",
        )
        self.assertEqual(opening.status_code, 201)
        response = self.client.get(f"{base}/dashboard/")
        self.assertEqual(response.status_code, 200)
        balances = {item["cashbox_id"]: item for item in response.data["cashbox_balances"]}
        self.assertEqual(balances[str(self.usd_cashbox.id)]["balance"], "125.50000000")
        self.assertEqual(balances[str(self.usd_cashbox.id)]["currency"], "USD")
        self.assertEqual(balances[str(self.afn_cashbox.id)]["balance"], "1000.00000000")


    def test_finance_lists_include_human_readable_customer_and_branch_names(self):
        customer = Customer.objects.create(
            organization=self.org, customer_no="C-LABEL", full_name="Customer Label",
        )
        self.client.force_authenticate(self.admin)
        created = self.client.post(f"/api/organizations/{self.org.id}/transactions/", {
            "branch_id": str(self.branch.id), "reference": "TX-LABEL-1", "kind": "buy",
            "customer_id": str(customer.id), "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "1", "rate": "70", "to_amount": "70",
        }, format="json")
        self.assertEqual(created.status_code, 201)
        transactions = self.client.get(f"/api/organizations/{self.org.id}/transactions/")
        self.assertEqual(transactions.data["transactions"][0]["customer_name"], "Customer Label")
        cashboxes = self.client.get(f"/api/organizations/{self.org.id}/cashboxes/")
        self.assertEqual(cashboxes.data["cashboxes"][0]["branch_name"], "Main")


    def test_staff_can_use_reciprocal_rate_for_reverse_currency_direction(self):
        staff = get_user_model().objects.create_user(username="inverse-rate-staff", password="test-pass-123")
        membership = OrganizationMembership.objects.create(
            organization=self.org, user=staff, status="active", is_primary_admin=False,
        )
        UserBranchAccess.objects.create(membership=membership, branch=self.branch)
        role = Role.objects.create(organization=self.org, name="Inverse Cashier", code="inverse-cashier")
        for code in ("transactions.create",):
            permission, _ = Permission.objects.get_or_create(code=code, defaults={"description": code})
            RolePermission.objects.create(role=role, permission=permission)
        MembershipRole.objects.create(membership=membership, role=role)
        ExchangeRate.objects.create(
            organization=self.org, branch=self.branch, base_currency=self.usd,
            quote_currency=self.afn, buy_rate="70", sell_rate="71",
            effective_at="2026-12-06T10:00:00+04:30",
        )
        self.client.force_authenticate(staff)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/transactions/",
            {
                "branch_id": str(self.branch.id), "reference": "TX-INVERSE-1", "kind": "buy",
                "from_currency": "AFN", "to_currency": "USD",
                "from_cashbox_id": str(self.afn_cashbox.id), "to_cashbox_id": str(self.usd_cashbox.id),
                "from_amount": "71", "rate": "0.0140845070", "to_amount": "1",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)


    def test_audit_events_support_filtered_cursor_pagination(self):
        self.client.force_authenticate(self.admin)
        customers_url = f"/api/organizations/{self.org.id}/customers/"
        for number in range(3):
            response = self.client.post(customers_url, {
                "customer_no": f"AUD-{number}", "full_name": f"Audit Customer {number}",
            }, format="json")
            self.assertEqual(response.status_code, 201)
        audit_url = f"/api/organizations/{self.org.id}/audit-events/"
        first = self.client.get(audit_url + "?limit=2&action=customer.created")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(len(first.data["events"]), 2)
        self.assertTrue(first.data["pagination"]["has_more"])
        self.assertEqual(first.data["events"][0]["action"], "customer.created")
        cursor = first.data["pagination"]["next_before_sequence"]
        second = self.client.get(audit_url + f"?limit=2&action=customer.created&before_sequence={cursor}")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(len(second.data["events"]), 1)
        self.assertFalse(second.data["pagination"]["has_more"])

    def test_audit_pagination_rejects_invalid_parameters(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/audit-events/?limit=0"
        self.assertEqual(self.client.get(url).status_code, 400)
        url = f"/api/organizations/{self.org.id}/audit-events/?before_sequence=-1"
        self.assertEqual(self.client.get(url).status_code, 400)

    def test_audit_events_can_be_filtered_by_accessible_branch(self):
        from apps.finance.services import record_audit_event
        second_branch = Branch.objects.create(
            organization=self.org, name="Second", code="SECOND"
        )
        record_audit_event(
            organization=self.org, branch=self.branch, actor=self.admin,
            action="test.branch.one", entity_type="test", entity_id="one", payload={}
        )
        record_audit_event(
            organization=self.org, branch=second_branch, actor=self.admin,
            action="test.branch.two", entity_type="test", entity_id="two", payload={}
        )
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/audit-events/?branch_id={self.branch.id}"
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["events"])
        self.assertTrue(all(
            event["branch_id"] == str(self.branch.id)
            for event in response.data["events"]
        ))

    def test_customer_update_rejects_duplicate_number_and_invalid_status(self):
        first = Customer.objects.create(
            organization=self.org, customer_no="C-EDIT-1", full_name="First Customer",
        )
        Customer.objects.create(
            organization=self.org, customer_no="C-EDIT-2", full_name="Second Customer",
        )
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/customers/{first.id}/"
        duplicate = self.client.patch(url, {"customer_no": "C-EDIT-2"}, format="json")
        self.assertEqual(duplicate.status_code, 409)
        invalid_status = self.client.patch(url, {"status": "deleted"}, format="json")
        self.assertEqual(invalid_status.status_code, 400)
        first.refresh_from_db()
        self.assertEqual(first.customer_no, "C-EDIT-1")
        self.assertEqual(first.status, Customer.Status.ACTIVE)

    def test_customer_update_requires_tenant_permission(self):
        customer = Customer.objects.create(
            organization=self.org, customer_no="C-SECURE", full_name="Protected Customer",
        )
        self.client.force_authenticate(self.other)
        response = self.client.patch(
            f"/api/organizations/{self.org.id}/customers/{customer.id}/",
            {"full_name": "Unauthorized Change"}, format="json",
        )
        self.assertEqual(response.status_code, 403)
        customer.refresh_from_db()
        self.assertEqual(customer.full_name, "Protected Customer")

    def test_customer_patch_rejects_unknown_fields_and_model_overflow(self):
        customer = Customer.objects.create(
            organization=self.org, customer_no="C-VALIDATE", full_name="Valid Customer",
        )
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/customers/{customer.id}/"
        unknown = self.client.patch(url, {"is_staff": True}, format="json")
        self.assertEqual(unknown.status_code, 400)
        too_long = self.client.patch(url, {"customer_no": "X" * 41}, format="json")
        self.assertEqual(too_long.status_code, 400)
        blank = self.client.patch(url, {"full_name": "   "}, format="json")
        self.assertEqual(blank.status_code, 400)
        empty = self.client.patch(url, {}, format="json")
        self.assertEqual(empty.status_code, 400)
        customer.refresh_from_db()
        self.assertEqual(customer.customer_no, "C-VALIDATE")
        self.assertEqual(customer.full_name, "Valid Customer")

    def test_customer_patch_audits_only_changed_field_names(self):
        from apps.finance.models import AuditEvent
        customer = Customer.objects.create(
            organization=self.org, customer_no="C-AUDIT", full_name="Audit Customer",
        )
        self.client.force_authenticate(self.admin)
        response = self.client.patch(
            f"/api/organizations/{self.org.id}/customers/{customer.id}/",
            {"full_name": "Updated Audit Customer", "phone": "+930000000"},
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        event = AuditEvent.objects.get(organization=self.org, action="customer.updated")
        self.assertEqual(event.payload["changed_fields"], ["full_name", "phone"])
        self.assertNotIn("phone", event.payload)
        self.assertNotIn("national_id", event.payload)

    def test_customer_create_rejects_unknown_fields_and_invalid_lengths(self):
        self.client.force_authenticate(self.admin)
        url = f"/api/organizations/{self.org.id}/customers/"
        unknown = self.client.post(url, {
            "customer_no": "C-NEW", "full_name": "New Customer", "organization_id": str(self.other_org.id),
        }, format="json")
        self.assertEqual(unknown.status_code, 400)
        too_long = self.client.post(url, {
            "customer_no": "X" * 41, "full_name": "New Customer",
        }, format="json")
        self.assertEqual(too_long.status_code, 400)
        wrong_type = self.client.post(url, {
            "customer_no": "C-TYPE", "full_name": "New Customer", "phone": 12345,
        }, format="json")
        self.assertEqual(wrong_type.status_code, 400)
        self.assertFalse(Customer.objects.filter(organization=self.org).exists())

    def test_dashboard_returns_seven_day_activity_series(self):
        self.client.force_authenticate(self.admin)
        base = f"/api/organizations/{self.org.id}"
        created = self.client.post(f"{base}/transactions/", {
            "branch_id": str(self.branch.id), "reference": "TX-DASH-TREND", "kind": "exchange",
            "from_currency": "USD", "to_currency": "AFN",
            "from_cashbox_id": str(self.usd_cashbox.id), "to_cashbox_id": str(self.afn_cashbox.id),
            "from_amount": "2", "rate": "70", "to_amount": "140",
        }, format="json")
        self.assertEqual(created.status_code, 201)
        response = self.client.get(f"{base}/dashboard/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["daily_activity"]), 7)
        self.assertEqual(sum(item["count"] for item in response.data["daily_activity"]), 1)
        self.assertEqual(response.data["daily_activity"][-1]["count"], 1)


    def test_internal_cashbox_transfer_posts_balanced_journal(self):
        from apps.finance.models import Cashbox, LedgerJournal
        self.client.force_authenticate(self.admin)
        destination = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="AFN-SECOND",
            name="AFN Second", currency=self.afn,
        )
        url = f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/"
        response = self.client.post(url, {
            "from_cashbox_id": str(self.afn_cashbox.id),
            "to_cashbox_id": str(destination.id),
            "amount": "250.00",
            "description": "Move funds to second counter",
        }, format="json")
        self.assertEqual(response.status_code, 201)
        journal = LedgerJournal.objects.get(pk=response.data["journal_id"])
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        balances = self.client.get(f"/api/organizations/{self.org.id}/cashboxes/balances/")
        by_id = {item["cashbox_id"]: item for item in balances.data["cashboxes"]}
        self.assertEqual(by_id[str(self.afn_cashbox.id)]["balance"], "750.00000000")
        self.assertEqual(by_id[str(destination.id)]["balance"], "250.00000000")

    def test_internal_cashbox_transfer_rejects_insufficient_funds(self):
        from apps.finance.models import Cashbox
        self.client.force_authenticate(self.admin)
        destination = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="AFN-THIRD",
            name="AFN Third", currency=self.afn,
        )
        response = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/",
            {
                "from_cashbox_id": str(self.afn_cashbox.id),
                "to_cashbox_id": str(destination.id),
                "amount": "1001",
            }, format="json",
        )
        self.assertEqual(response.status_code, 409)
        balances = self.client.get(f"/api/organizations/{self.org.id}/cashboxes/balances/")
        by_id = {item["cashbox_id"]: item for item in balances.data["cashboxes"]}
        self.assertEqual(by_id[str(self.afn_cashbox.id)]["balance"], "1000.00000000")
        self.assertEqual(by_id[str(destination.id)]["balance"], "0.00000000")

    def test_internal_cashbox_transfer_rejects_cross_branch_and_currency(self):
        from apps.finance.models import Cashbox
        self.client.force_authenticate(self.admin)
        other_branch = Branch.objects.create(organization=self.org, name="Other", code="OTHER-TRANSFER")
        other_branch_box = Cashbox.objects.create(
            organization=self.org, branch=other_branch, code="AFN-OTHER",
            name="AFN Other", currency=self.afn,
        )
        url = f"/api/organizations/{self.org.id}/cashboxes/internal-transfer/"
        cross_branch = self.client.post(url, {
            "from_cashbox_id": str(self.afn_cashbox.id),
            "to_cashbox_id": str(other_branch_box.id), "amount": "10",
        }, format="json")
        self.assertEqual(cross_branch.status_code, 400)
        different_currency = self.client.post(url, {
            "from_cashbox_id": str(self.afn_cashbox.id),
            "to_cashbox_id": str(self.usd_cashbox.id), "amount": "10",
        }, format="json")
        self.assertEqual(different_currency.status_code, 400)


    def test_accounting_journal_register_lists_posted_documents_and_entry_details(self):
        from apps.finance.models import LedgerJournal
        post_journal(
            organization=self.org, branch=self.branch, reference="JOURNAL-REGISTER-001",
            description="Register test document", created_by=self.admin,
            lines=[
                {"account_code": "CASHBOX:REGISTER", "currency": self.usd, "debit": "25", "credit": "0"},
                {"account_code": "TEST_CLEARING", "currency": self.usd, "debit": "0", "credit": "25"},
            ],
        )
        self.client.force_authenticate(self.admin)
        response = self.client.get(f"/api/organizations/{self.org.id}/accounting/journals/?q=JOURNAL-REGISTER")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["pagination"]["total"], 1)
        journal = response.data["journals"][0]
        self.assertEqual(journal["reference"], "JOURNAL-REGISTER-001")
        self.assertEqual(journal["status"], LedgerJournal.Status.POSTED)
        self.assertEqual(len(journal["entries"]), 2)
        self.assertEqual(journal["entries"][0]["currency"], "USD")
        self.assertEqual(journal["created_by"], self.admin.username)

    def test_accounting_journal_register_scopes_branch_and_rejects_invalid_dates(self):
        second = Branch.objects.create(organization=self.org, name="Second Register", code="REG-SECOND")
        post_journal(
            organization=self.org, branch=self.branch, reference="JOURNAL-MAIN-001",
            lines=[
                {"account_code": "MAIN_DEBIT", "currency": self.usd, "debit": "10", "credit": "0"},
                {"account_code": "MAIN_CREDIT", "currency": self.usd, "debit": "0", "credit": "10"},
            ],
        )
        post_journal(
            organization=self.org, branch=second, reference="JOURNAL-SECOND-001",
            lines=[
                {"account_code": "SECOND_DEBIT", "currency": self.usd, "debit": "20", "credit": "0"},
                {"account_code": "SECOND_CREDIT", "currency": self.usd, "debit": "0", "credit": "20"},
            ],
        )
        self.client.force_authenticate(self.admin)
        base = f"/api/organizations/{self.org.id}/accounting/journals/"
        scoped = self.client.get(base, {"branch_id": str(self.branch.id), "q": "JOURNAL-MAIN-001"})
        self.assertEqual(scoped.status_code, 200)
        self.assertEqual([item["reference"] for item in scoped.data["journals"]], ["JOURNAL-MAIN-001"])
        invalid = self.client.get(base, {"from_date": "07-12-2026"})
        self.assertEqual(invalid.status_code, 400)
        reversed_range = self.client.get(base, {"from_date": "2026-12-08", "to_date": "2026-12-01"})
        self.assertEqual(reversed_range.status_code, 400)


class CashboxPhysicalCountAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.counter = User.objects.create_user(username="cash-counter", password="test-pass-123")
        self.approver = User.objects.create_user(username="cash-approver", password="test-pass-123")
        self.org = Organization.objects.create(name="Cash Count Org", slug="cash-count-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.counter, status="active", is_primary_admin=True)
        OrganizationMembership.objects.create(organization=self.org, user=self.approver, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Count Main", code="COUNT-MAIN")
        self.currency = Currency.objects.create(code="EUR", name="Euro", decimal_places=2)
        from apps.finance.models import Cashbox
        self.box = Cashbox.objects.create(organization=self.org, branch=self.branch, code="EUR-COUNT", name="Euro Cash", currency=self.currency)
        self.client = APIClient()

    def _create_count(self, amount):
        self.client.force_authenticate(self.counter)
        return self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/counts/",
            {"cashbox_id": str(self.box.id), "counted_balance": str(amount), "note": "End of shift"},
            format="json",
        )

    def test_physical_count_overage_requires_different_approver_and_posts_journal(self):
        from apps.finance.models import CashCountSession, LedgerJournal, LedgerEntry
        created = self._create_count("125.50")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["book_balance"], "0")
        self.assertEqual(created.data["difference"], "125.50")
        self.client.force_authenticate(self.counter)
        self_approval = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/counts/{created.data['id']}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(self_approval.status_code, 403)
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/counts/{created.data['id']}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(approved.status_code, 200)
        session = CashCountSession.objects.get(pk=created.data["id"])
        self.assertEqual(session.status, CashCountSession.Status.APPROVED)
        journal = LedgerJournal.objects.get(pk=approved.data["journal_id"])
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        entries = list(LedgerEntry.objects.filter(journal=journal))
        self.assertEqual(sum((e.debit for e in entries), start=0), Decimal("125.50"))
        self.assertEqual(sum((e.credit for e in entries), start=0), Decimal("125.50"))

    def test_physical_count_rejects_stale_book_balance(self):
        created = self._create_count("100")
        self.assertEqual(created.status_code, 201)
        post_journal(
            organization=self.org, branch=self.branch, reference="AFTER-COUNT",
            lines=[
                {"account_code": f"CASHBOX:{self.box.id}", "currency": self.currency, "debit": "10", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.currency, "debit": "0", "credit": "10"},
            ],
        )
        self.client.force_authenticate(self.approver)
        response = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/counts/{created.data['id']}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(response.status_code, 409)


    def test_physical_count_shortage_posts_balanced_adjustment(self):
        from apps.finance.models import LedgerEntry, LedgerJournal
        post_journal(
            organization=self.org, branch=self.branch, reference="COUNT-SHORT-OPEN",
            lines=[
                {"account_code": f"CASHBOX:{self.box.id}", "currency": self.currency, "debit": "200", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.currency, "debit": "0", "credit": "200"},
            ],
        )
        created = self._create_count("150")
        self.assertEqual(created.status_code, 201)
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/counts/{created.data['id']}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(approved.status_code, 200)
        journal = LedgerJournal.objects.get(pk=approved.data["journal_id"])
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        entries = list(LedgerEntry.objects.filter(journal=journal))
        shortage = next(entry for entry in entries if entry.account_code == "CASH_SHORTAGE")
        cashbox = next(entry for entry in entries if entry.account_code == f"CASHBOX:{self.box.id}")
        self.assertEqual(shortage.debit, Decimal("50"))
        self.assertEqual(cashbox.credit, Decimal("50"))

    def test_physical_count_with_no_difference_approves_without_journal(self):
        from apps.finance.models import CashCountSession, LedgerJournal
        created = self._create_count("0")
        self.assertEqual(created.status_code, 201)
        before = LedgerJournal.objects.count()
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"/api/organizations/{self.org.id}/cashboxes/counts/{created.data['id']}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(approved.status_code, 200)
        self.assertIsNone(approved.data["journal_id"])
        self.assertEqual(LedgerJournal.objects.count(), before)
        self.assertEqual(CashCountSession.objects.get(pk=created.data["id"]).status, CashCountSession.Status.APPROVED)


class CashboxShiftAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.cashier = User.objects.create_user(username="shift-cashier", password="test-pass-123")
        self.manager = User.objects.create_user(username="shift-manager", password="test-pass-123")
        self.org = Organization.objects.create(name="Shift Org", slug="shift-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.cashier, status="active", is_primary_admin=True)
        OrganizationMembership.objects.create(organization=self.org, user=self.manager, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Shift Main", code="SHIFT-MAIN")
        self.currency = Currency.objects.create(code="GBP", name="Pound Sterling", decimal_places=2)
        from apps.finance.models import Cashbox
        self.box = Cashbox.objects.create(organization=self.org, branch=self.branch, code="GBP-SHIFT", name="Shift Cash", currency=self.currency)
        post_journal(
            organization=self.org, branch=self.branch, reference="SHIFT-OPENING",
            lines=[
                {"account_code": f"CASHBOX:{self.box.id}", "currency": self.currency, "debit": "300", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.currency, "debit": "0", "credit": "300"},
            ],
        )
        self.client = APIClient()
        self.client.force_authenticate(self.cashier)

    def test_shift_open_close_requires_separate_approval_and_posts_shortage(self):
        from apps.finance.models import CashboxShift, LedgerEntry, LedgerJournal
        base = f"/api/organizations/{self.org.id}/cashboxes/shifts/"
        opened = self.client.post(base, {"cashbox_id": str(self.box.id), "note": "Morning shift"}, format="json")
        self.assertEqual(opened.status_code, 201)
        duplicate = self.client.post(base, {"cashbox_id": str(self.box.id)}, format="json")
        self.assertEqual(duplicate.status_code, 409)
        close = self.client.post(f"{base}{opened.data['id']}/close/", {"counted_balance": "280", "note": "Closing count"}, format="json")
        self.assertEqual(close.status_code, 200)
        self.assertEqual(Decimal(close.data["difference"]), Decimal("-20"))
        self_approval = self.client.post(f"{base}{opened.data['id']}/action/", {"action": "approve"}, format="json")
        self.assertEqual(self_approval.status_code, 403)
        self.client.force_authenticate(self.manager)
        approved = self.client.post(f"{base}{opened.data['id']}/action/", {"action": "approve"}, format="json")
        self.assertEqual(approved.status_code, 200)
        shift = CashboxShift.objects.get(pk=opened.data["id"])
        self.assertEqual(shift.status, CashboxShift.Status.CLOSED)
        journal = LedgerJournal.objects.get(pk=approved.data["journal_id"])
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        shortage = LedgerEntry.objects.get(journal=journal, account_code="CASH_SHORTAGE")
        self.assertEqual(shortage.debit, Decimal("20"))

    def test_shift_closing_rejects_stale_ledger_before_approval(self):
        from apps.finance.models import CashboxShift
        base = f"/api/organizations/{self.org.id}/cashboxes/shifts/"
        opened = self.client.post(base, {"cashbox_id": str(self.box.id)}, format="json")
        self.assertEqual(opened.status_code, 201)
        close = self.client.post(f"{base}{opened.data['id']}/close/", {"counted_balance": "300"}, format="json")
        self.assertEqual(close.status_code, 200)
        post_journal(
            organization=self.org, branch=self.branch, reference="SHIFT-POST-CLOSE",
            lines=[
                {"account_code": f"CASHBOX:{self.box.id}", "currency": self.currency, "debit": "5", "credit": "0"},
                {"account_code": "SHIFT_CLEARING", "currency": self.currency, "debit": "0", "credit": "5"},
            ],
        )
        self.client.force_authenticate(self.manager)
        response = self.client.post(f"{base}{opened.data['id']}/action/", {"action": "approve"}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(CashboxShift.objects.get(pk=opened.data["id"]).status, CashboxShift.Status.PENDING_APPROVAL)


    def test_cashbox_shift_records_cannot_be_mutated_outside_workflow(self):
        from apps.finance.models import CashboxShift
        base = f"/api/organizations/{self.org.id}/cashboxes/shifts/"
        opened = self.client.post(base, {"cashbox_id": str(self.box.id), "note": "Original opening note"}, format="json")
        self.assertEqual(opened.status_code, 201)
        shift = CashboxShift.objects.get(pk=opened.data["id"])
        with self.assertRaises(ValueError):
            CashboxShift.objects.filter(pk=shift.pk).update(note="Tampered note")
        shift.note = "Tampered through instance"
        with self.assertRaises(ValueError):
            shift.save()
        shift.refresh_from_db()
        self.assertEqual(shift.note, "Original opening note")

    def test_cashbox_shift_closing_cannot_be_submitted_by_another_user(self):
        base = f"/api/organizations/{self.org.id}/cashboxes/shifts/"
        opened = self.client.post(base, {"cashbox_id": str(self.box.id)}, format="json")
        self.assertEqual(opened.status_code, 201)
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            f"{base}{opened.data['id']}/close/", {"counted_balance": "300"}, format="json"
        )
        self.assertEqual(response.status_code, 403)


    def test_shift_closing_overage_posts_balanced_adjustment(self):
        from apps.finance.models import CashboxShift, LedgerEntry, LedgerJournal
        base = f"/api/organizations/{self.org.id}/cashboxes/shifts/"
        opened = self.client.post(base, {"cashbox_id": str(self.box.id)}, format="json")
        self.assertEqual(opened.status_code, 201)
        close = self.client.post(
            f"{base}{opened.data['id']}/close/", {"counted_balance": "315"}, format="json"
        )
        self.assertEqual(close.status_code, 200)
        self.client.force_authenticate(self.manager)
        approved = self.client.post(
            f"{base}{opened.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(approved.status_code, 200)
        journal = LedgerJournal.objects.get(pk=approved.data["journal_id"])
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        overage = LedgerEntry.objects.get(journal=journal, account_code="CASH_OVERAGE")
        cashbox_entry = LedgerEntry.objects.get(journal=journal, account_code=f"CASHBOX:{self.box.id}")
        self.assertEqual(overage.credit, Decimal("15"))
        self.assertEqual(cashbox_entry.debit, Decimal("15"))
        self.assertEqual(CashboxShift.objects.get(pk=opened.data["id"]).status, CashboxShift.Status.CLOSED)

    def test_shift_closing_zero_difference_creates_no_adjustment_journal(self):
        from apps.finance.models import CashboxShift, LedgerJournal
        base = f"/api/organizations/{self.org.id}/cashboxes/shifts/"
        opened = self.client.post(base, {"cashbox_id": str(self.box.id)}, format="json")
        self.assertEqual(opened.status_code, 201)
        before = LedgerJournal.objects.count()
        close = self.client.post(
            f"{base}{opened.data['id']}/close/", {"counted_balance": "300"}, format="json"
        )
        self.assertEqual(close.status_code, 200)
        self.client.force_authenticate(self.manager)
        approved = self.client.post(
            f"{base}{opened.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(approved.status_code, 200)
        self.assertIsNone(approved.data["journal_id"])
        self.assertEqual(LedgerJournal.objects.count(), before)
        self.assertEqual(CashboxShift.objects.get(pk=opened.data["id"]).status, CashboxShift.Status.CLOSED)


class BankAccountAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_user(username="bank-admin", password="test-pass-123")
        self.org = Organization.objects.create(name="Bank Org", slug="bank-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.admin, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Bank Main", code="BANK-MAIN")
        self.currency = Currency.objects.create(code="GBP", name="Pound Sterling", decimal_places=2)
        from apps.finance.models import Cashbox
        self.box = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="GBP-BANK-CASH",
            name="Bank Cash", currency=self.currency,
        )
        post_journal(
            organization=self.org, branch=self.branch, reference="BANK-API-OPEN",
            lines=[
                {"account_code": f"CASHBOX:{self.box.id}", "currency": self.currency, "debit": "300", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.currency, "debit": "0", "credit": "300"},
            ],
        )
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.base = f"/api/organizations/{self.org.id}/banks/"

    def test_bank_account_creation_and_cash_deposit_withdrawal_post_balanced_journals(self):
        from apps.finance.models import BankAccount, LedgerEntry, LedgerJournal
        created = self.client.post(self.base, {
            "code": "BANK-MAIN", "bank_name": "Example Bank", "account_name": "Operating",
            "account_number": "123456789012", "branch_id": str(self.branch.id), "currency": self.currency.code,
        }, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["account_number_masked"], "********9012")
        bank_id = created.data["id"]
        deposit = self.client.post(self.base+"transfers/", {
            "bank_account_id": bank_id, "cashbox_id": str(self.box.id), "direction": "deposit", "amount": "125",
        }, format="json")
        self.assertEqual(deposit.status_code, 201)
        withdrawal = self.client.post(self.base+"transfers/", {
            "bank_account_id": bank_id, "cashbox_id": str(self.box.id), "direction": "withdrawal", "amount": "25",
        }, format="json")
        self.assertEqual(withdrawal.status_code, 201)
        account = BankAccount.objects.get(pk=bank_id)
        entries = list(LedgerEntry.objects.filter(account_code=f"BANK:{account.id}", journal__status=LedgerJournal.Status.POSTED))
        self.assertEqual(sum((e.debit for e in entries), Decimal("0")) - sum((e.credit for e in entries), Decimal("0")), Decimal("100"))
        listed = self.client.get(self.base)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.data["bank_accounts"][0]["balance"], "100.00000000")
        self.assertEqual(listed.data["bank_accounts"][0]["account_number_masked"], "********9012")

    def test_bank_transfer_rejects_insufficient_source_and_cross_currency(self):
        from apps.finance.models import BankAccount, Cashbox, LedgerJournal
        bank = BankAccount.objects.create(
            organization=self.org, branch=self.branch, code="BANK-EMPTY", bank_name="Example",
            account_name="Empty", account_number="000001", currency=self.currency,
        )
        insufficient = self.client.post(self.base+"transfers/", {
            "bank_account_id": str(bank.id), "cashbox_id": str(self.box.id),
            "direction": "withdrawal", "amount": "1",
        }, format="json")
        self.assertEqual(insufficient.status_code, 409)
        before = LedgerJournal.objects.count()
        afn = Currency.objects.create(code="AFN", name="Afghan Afghani")
        afn_box = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="AFN-BANK-CASH",
            name="AFN Bank Cash", currency=afn,
        )
        cross_currency = self.client.post(self.base+"transfers/", {
            "bank_account_id": str(bank.id), "cashbox_id": str(afn_box.id),
            "direction": "deposit", "amount": "1",
        }, format="json")
        self.assertEqual(cross_currency.status_code, 400)
        self.assertEqual(LedgerJournal.objects.count(), before)

    def test_bank_account_list_masks_number_and_scopes_tenant(self):
        from apps.finance.models import BankAccount
        BankAccount.objects.create(
            organization=self.org, branch=self.branch, code="BANK-PRIVATE", bank_name="Private Bank",
            account_name="Settlement", account_number="987654321", currency=self.currency,
        )
        response = self.client.get(self.base)
        self.assertEqual(response.status_code, 200)
        row = next(item for item in response.data["bank_accounts"] if item["code"] == "BANK-PRIVATE")
        self.assertEqual(row["account_number_masked"], "*****4321")
        self.assertNotIn("account_number", row)


class BankReconciliationAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.creator = User.objects.create_user(username="bank-recon-creator", password="test-pass-123")
        self.approver = User.objects.create_user(username="bank-recon-approver", password="test-pass-123")
        self.org = Organization.objects.create(name="Bank Recon Org", slug="bank-recon-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.creator, status="active", is_primary_admin=True)
        OrganizationMembership.objects.create(organization=self.org, user=self.approver, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Bank Recon Main", code="BANK-RECON-MAIN")
        self.currency = Currency.objects.create(code="NOK", name="Norwegian Krone", decimal_places=2)
        from apps.finance.models import BankAccount
        self.bank = BankAccount.objects.create(
            organization=self.org, branch=self.branch, code="NOK-MAIN",
            bank_name="Example Bank", account_name="Operating",
            account_number="9988776655", currency=self.currency,
        )
        self.client = APIClient()
        self.base = f"/api/organizations/{self.org.id}/banks/reconciliations/"
        self.client.force_authenticate(self.creator)

    def _create(self, statement_balance="0"):
        return self.client.post(self.base, {
            "bank_account_id": str(self.bank.id),
            "statement_date": timezone.localdate().isoformat(),
            "statement_balance": statement_balance,
            "note": "Monthly statement",
        }, format="json")

    def test_matching_bank_statement_requires_independent_approval(self):
        from apps.finance.models import BankReconciliation
        created = self._create("0")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(Decimal(created.data["difference"]), Decimal("0"))
        same_user = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(same_user.status_code, 403)
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(approved.status_code, 200)
        item = BankReconciliation.objects.get(pk=created.data["id"])
        self.assertEqual(item.status, BankReconciliation.Status.RECONCILED)
        self.assertEqual(item.approved_by, self.approver)

    def test_unmatched_bank_statement_cannot_be_marked_reconciled(self):
        from apps.finance.models import BankReconciliation
        created = self._create("25")
        self.assertEqual(created.status_code, 201)
        self.client.force_authenticate(self.approver)
        response = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(BankReconciliation.objects.get(pk=created.data["id"]).status, BankReconciliation.Status.PENDING)

    def test_bank_reconciliation_rejects_stale_ledger_snapshot(self):
        from apps.finance.models import BankReconciliation
        created = self._create("0")
        self.assertEqual(created.status_code, 201)
        post_journal(
            organization=self.org, branch=self.branch, reference="BANK-RECON-AFTER",
            lines=[
                {"account_code": f"BANK:{self.bank.id}", "currency": self.currency, "debit": "10", "credit": "0"},
                {"account_code": "BANK_CLEARING", "currency": self.currency, "debit": "0", "credit": "10"},
            ],
        )
        self.client.force_authenticate(self.approver)
        response = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(BankReconciliation.objects.get(pk=created.data["id"]).status, BankReconciliation.Status.PENDING)

    def test_bank_reconciliation_list_is_branch_scoped_and_excludes_full_account_number(self):
        created = self._create("0")
        self.assertEqual(created.status_code, 201)
        response = self.client.get(self.base)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["reconciliations"][0]["bank_code"], "NOK-MAIN")
        self.assertNotIn("account_number", response.data["reconciliations"][0])


class CashVoucherAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.creator = User.objects.create_user(username="voucher-creator", password="test-pass-123")
        self.approver = User.objects.create_user(username="voucher-approver", password="test-pass-123")
        self.org = Organization.objects.create(name="Voucher Org", slug="voucher-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.creator, status="active", is_primary_admin=True)
        OrganizationMembership.objects.create(organization=self.org, user=self.approver, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Voucher Main", code="VOUCHER-MAIN")
        self.currency = Currency.objects.create(code="CHF", name="Swiss Franc", decimal_places=2)
        from apps.finance.models import Cashbox
        self.box = Cashbox.objects.create(
            organization=self.org, branch=self.branch, code="CHF-MAIN",
            name="Main CHF", currency=self.currency,
        )
        post_journal(
            organization=self.org, branch=self.branch, reference="VOUCHER-OPEN",
            lines=[
                {"account_code": f"CASHBOX:{self.box.id}", "currency": self.currency, "debit": "500", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.currency, "debit": "0", "credit": "500"},
            ],
        )
        self.client = APIClient()
        self.client.force_authenticate(self.creator)
        self.base = f"/api/organizations/{self.org.id}/cash-vouchers/"

    def _create(self, kind="expense", amount="75"):
        return self.client.post(self.base, {
            "kind": kind, "category_code": "RENT", "description": "Monthly office rent",
            "amount": amount, "cashbox_id": str(self.box.id),
        }, format="json")

    def test_expense_requires_independent_approval_and_posts_balanced_journal(self):
        from apps.finance.models import CashVoucher, LedgerEntry
        created = self._create()
        self.assertEqual(created.status_code, 201, created.data)
        self.assertEqual(created.data["status"], "pending")
        self.assertEqual(self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        ).status_code, 403)
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        voucher = CashVoucher.objects.get(pk=created.data["id"])
        self.assertEqual(voucher.status, CashVoucher.Status.POSTED)
        expense = LedgerEntry.objects.get(journal_id=approved.data["journal_id"], account_code="OPERATING_EXPENSE:RENT")
        cash = LedgerEntry.objects.get(journal_id=approved.data["journal_id"], account_code=f"CASHBOX:{self.box.id}")
        self.assertEqual(expense.debit, Decimal("75"))
        self.assertEqual(cash.credit, Decimal("75"))

    def test_income_posts_cashbox_debit_and_income_credit(self):
        from apps.finance.models import LedgerEntry
        created = self._create(kind="income", amount="25")
        self.assertEqual(created.status_code, 201, created.data)
        self.client.force_authenticate(self.approver)
        approved = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(approved.status_code, 200, approved.data)
        cash = LedgerEntry.objects.get(journal_id=approved.data["journal_id"], account_code=f"CASHBOX:{self.box.id}")
        income = LedgerEntry.objects.get(journal_id=approved.data["journal_id"], account_code="OPERATING_INCOME:RENT")
        self.assertEqual(cash.debit, Decimal("25"))
        self.assertEqual(income.credit, Decimal("25"))

    def test_expense_rejects_insufficient_balance_and_invalid_fields(self):
        created = self._create(amount="900")
        self.assertEqual(created.status_code, 201)
        self.client.force_authenticate(self.approver)
        response = self.client.post(
            f"{self.base}{created.data['id']}/action/", {"action": "approve"}, format="json"
        )
        self.assertEqual(response.status_code, 409)
        invalid = self.client.post(self.base, {
            "kind": "expense", "category_code": "bad code", "description": "x",
            "amount": "1", "cashbox_id": str(self.box.id),
        }, format="json")
        self.assertEqual(invalid.status_code, 400)
