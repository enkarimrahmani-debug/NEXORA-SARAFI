from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.branches.models import Branch
from apps.finance.models import Cashbox, Currency, LedgerEntry, LedgerJournal
from apps.finance.services import post_journal, verify_audit_chain
from apps.organizations.models import Organization, OrganizationMembership
from apps.remittances.models import Agent, Remittance


class RemittanceWorkflowTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.maker = User.objects.create_user(username="remit-maker", password="test-pass-123")
        self.checker = User.objects.create_user(username="remit-checker", password="test-pass-123")
        self.org = Organization.objects.create(name="Remittance Org", slug="remittance-org", status="active")
        OrganizationMembership.objects.create(
            organization=self.org, user=self.maker, status="active", is_primary_admin=True
        )
        OrganizationMembership.objects.create(
            organization=self.org, user=self.checker, status="active", is_primary_admin=True
        )
        self.origin = Branch.objects.create(organization=self.org, name="Origin", code="ORIGIN")
        self.destination = Branch.objects.create(organization=self.org, name="Destination", code="DEST")
        self.usd = Currency.objects.create(code="USD", name="US Dollar")
        self.source = Cashbox.objects.create(
            organization=self.org, branch=self.origin, code="ORIGIN-USD",
            name="Origin USD", currency=self.usd,
        )
        self.payout = Cashbox.objects.create(
            organization=self.org, branch=self.destination, code="DEST-USD",
            name="Destination USD", currency=self.usd,
        )
        post_journal(
            organization=self.org, branch=self.destination, reference="REMIT-DEST-OPEN",
            lines=[
                {"account_code": f"CASHBOX:{self.payout.pk}", "currency": self.usd, "debit": "500", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": self.usd, "debit": "0", "credit": "500"},
            ],
        )
        self.agent = Agent.objects.create(
            organization=self.org, branch=self.destination, code="AG-001", name="Destination Agent"
        )
        self.client = APIClient()

    def create_remittance(self):
        self.client.force_authenticate(self.maker)
        response = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/",
            {
                "reference": "REM-001", "origin_branch_id": str(self.origin.pk),
                "destination_branch_id": str(self.destination.pk), "agent_id": str(self.agent.pk),
                "sender_name": "Sender One", "receiver_name": "Receiver One",
                "receiver_phone": "0700000000", "currency": "USD", "amount": "125.00",
                "source_cashbox_id": str(self.source.pk), "note": "Test remittance",
            }, format="json",
        )
        self.assertEqual(response.status_code, 201)
        return response.data["id"]

    def test_remittance_requires_separate_approval_and_posts_balanced_journals(self):
        remittance_id = self.create_remittance()
        self.client.force_authenticate(self.maker)
        self_approval = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(self_approval.status_code, 409)

        self.client.force_authenticate(self.checker)
        approved = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["status"], Remittance.Status.APPROVED)
        funding_journal = LedgerJournal.objects.get(reference="REM-FUND-REM-001")
        self.assertEqual(funding_journal.status, LedgerJournal.Status.POSTED)
        self.assertEqual(funding_journal.entries.count(), 2)

        paid = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "pay", "payout_cashbox_id": str(self.payout.pk)}, format="json",
        )
        self.assertEqual(paid.status_code, 200)
        self.assertEqual(paid.data["status"], Remittance.Status.PAID)
        payout_journal = LedgerJournal.objects.get(reference="REM-PAY-REM-001")
        self.assertEqual(payout_journal.status, LedgerJournal.Status.POSTED)
        self.assertEqual(payout_journal.entries.count(), 2)
        payable = LedgerEntry.objects.filter(
            journal__status=LedgerJournal.Status.POSTED, account_code="REMITTANCE_PAYABLE",
            currency=self.usd,
        )
        self.assertEqual(sum((entry.credit for entry in payable), start=0), sum((entry.debit for entry in payable), start=0))
        self.assertTrue(verify_audit_chain(self.org)[0])

    def test_remittance_api_rejects_foreign_branch_and_unknown_fields(self):
        self.client.force_authenticate(self.maker)
        other_org = Organization.objects.create(name="Foreign", slug="foreign-remittance", status="active")
        foreign_branch = Branch.objects.create(organization=other_org, name="Foreign", code="FOREIGN")
        url = f"/api/organizations/{self.org.pk}/remittances/"
        base = {
            "reference": "REM-FOREIGN", "origin_branch_id": str(self.origin.pk),
            "destination_branch_id": str(foreign_branch.pk), "sender_name": "Sender",
            "receiver_name": "Receiver", "currency": "USD", "amount": "10",
            "source_cashbox_id": str(self.source.pk),
        }
        denied = self.client.post(url, base, format="json")
        self.assertEqual(denied.status_code, 403)
        invalid = self.client.post(url, {**base, "destination_branch_id": str(self.destination.pk), "unexpected": True}, format="json")
        self.assertEqual(invalid.status_code, 400)

    def test_agent_codes_are_unique_per_organization(self):
        self.client.force_authenticate(self.maker)
        response = self.client.post(
            f"/api/organizations/{self.org.pk}/agents/",
            {"branch_id": str(self.destination.pk), "code": "AG-001", "name": "Duplicate"},
            format="json",
        )
        self.assertEqual(response.status_code, 409, response.data)


    def test_agent_paid_remittance_creates_payable_and_agent_settlement_clears_it(self):
        from apps.remittances.models import AgentSettlement
        remittance_id = self.create_remittance()
        self.client.force_authenticate(self.checker)
        approved = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(approved.status_code, 200)
        paid = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "pay", "payout_method": "agent"}, format="json",
        )
        self.assertEqual(paid.status_code, 200, paid.data)
        self.assertEqual(paid.data["status"], Remittance.Status.PAID)
        self.assertEqual(
            LedgerEntry.objects.filter(
                journal__reference="REM-PAY-REM-001", account_code=f"AGENT_CLEARING:{self.agent.pk}",
                credit=125,
            ).count(), 1,
        )

        self.client.force_authenticate(self.maker)
        created = self.client.post(
            f"/api/organizations/{self.org.pk}/agent-settlements/",
            {
                "reference": "AGSET-001", "branch_id": str(self.destination.pk),
                "agent_id": str(self.agent.pk), "currency": "USD",
                "amount": "125", "cashbox_id": str(self.payout.pk),
            }, format="json",
        )
        self.assertEqual(created.status_code, 201, created.data)
        settlement_id = created.data["id"]

        self.client.force_authenticate(self.checker)
        posted = self.client.post(
            f"/api/organizations/{self.org.pk}/agent-settlements/{settlement_id}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(posted.status_code, 200, posted.data)
        self.assertEqual(posted.data["status"], AgentSettlement.Status.POSTED)
        agent_entries = LedgerEntry.objects.filter(
            journal__status=LedgerJournal.Status.POSTED,
            account_code=f"AGENT_CLEARING:{self.agent.pk}", currency=self.usd,
        )
        due = sum((entry.credit for entry in agent_entries), start=0) - sum(
            (entry.debit for entry in agent_entries), start=0
        )
        self.assertEqual(due, 0)

    def test_remittance_cannot_be_paid_twice(self):
        remittance_id = self.create_remittance()
        self.client.force_authenticate(self.checker)
        approved = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "approve"}, format="json",
        )
        self.assertEqual(approved.status_code, 200)
        paid = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "pay", "payout_cashbox_id": str(self.payout.pk)}, format="json",
        )
        self.assertEqual(paid.status_code, 200)
        duplicate = self.client.post(
            f"/api/organizations/{self.org.pk}/remittances/{remittance_id}/action/",
            {"action": "pay", "payout_cashbox_id": str(self.payout.pk)}, format="json",
        )
        self.assertEqual(duplicate.status_code, 409)
