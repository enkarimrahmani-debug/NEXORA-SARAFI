from decimal import Decimal
from django.test import TestCase
from rest_framework.test import APIClient
from apps.organizations.models import Organization, OrganizationMembership, OrganizationMembership
from apps.branches.models import Branch
from apps.finance.models import Currency, LedgerEntry, LedgerJournal
from django.contrib.auth import get_user_model


class FinanceRateAndReportTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="rates-admin", password="test-pass-123")
        self.org = Organization.objects.create(name="Rates Org", slug="rates-org", status="active")
        OrganizationMembership.objects.create(organization=self.org, user=self.user, status="active", is_primary_admin=True)
        self.branch = Branch.objects.create(organization=self.org, name="Main", code="MAIN")
        OrganizationMembership.objects.create(
            organization=self.org, user=self.user, status="active", is_primary_admin=True,
        )
        self.usd = Currency.objects.create(code="USD", name="US Dollar")
        self.afn = Currency.objects.create(code="AFN", name="Afghan Afghani")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_admin_can_create_exchange_rate(self):
        response = self.client.post(
            f"/api/organizations/{self.org.id}/rates/",
            {
                "branch_id": str(self.branch.id),
                "base_currency": "USD", "quote_currency": "AFN",
                "buy_rate": "69.5", "sell_rate": "70",
                "effective_at": "2026-12-06T10:00:00+04:30",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)

    def test_accounting_report_uses_posted_entries(self):
        journal = LedgerJournal.objects.create(
            organization=self.org, branch=self.branch, reference="RPT-001",
            status=LedgerJournal.Status.POSTED,
        )
        LedgerEntry.objects.create(
            journal=journal, branch=self.branch, account_code="CASH",
            currency=self.usd, debit=Decimal("80"), credit=Decimal("0"),
        )
        LedgerEntry.objects.create(
            journal=journal, branch=self.branch, account_code="CUSTOMER",
            currency=self.usd, debit=Decimal("0"), credit=Decimal("80"),
        )
        response = self.client.get(f"/api/organizations/{self.org.id}/accounting/balances/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["balances"]), 2)
