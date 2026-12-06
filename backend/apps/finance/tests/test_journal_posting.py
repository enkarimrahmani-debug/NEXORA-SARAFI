from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.organizations.models import Organization
from apps.branches.models import Branch
from apps.finance.models import Currency, LedgerEntry, LedgerJournal
from apps.finance.services import post_journal


class JournalPostingTests(TestCase):
    def setUp(self):
        self.organization = Organization.objects.create(
            name="Test Exchange", slug="test-exchange",
            status=Organization.Status.ACTIVE,
        )
        self.branch = Branch.objects.create(
            organization=self.organization, name="Main", code="MAIN",
        )
        self.usd = Currency.objects.create(code="USD", name="US Dollar")
        self.user = get_user_model().objects.create_user(
            username="finance-test", password="not-used-in-test",
        )

    def test_balanced_journal_posts_atomically(self):
        journal = post_journal(
            organization=self.organization,
            branch=self.branch,
            reference="JRN-001",
            created_by=self.user,
            lines=[
                {"account_code": "CASH", "currency": self.usd, "debit": "100", "credit": "0"},
                {"account_code": "CUSTOMER", "currency": self.usd, "debit": "0", "credit": "100"},
            ],
        )
        self.assertEqual(journal.status, LedgerJournal.Status.POSTED)
        self.assertEqual(journal.entries.count(), 2)

    def test_unbalanced_journal_is_rejected_without_persisting(self):
        with self.assertRaises(ValueError):
            post_journal(
                organization=self.organization,
                branch=self.branch,
                reference="JRN-BAD",
                lines=[
                    {"account_code": "CASH", "currency": self.usd, "debit": "100", "credit": "0"},
                    {"account_code": "CUSTOMER", "currency": self.usd, "debit": "0", "credit": "90"},
                ],
            )
        self.assertFalse(LedgerJournal.objects.filter(reference="JRN-BAD").exists())

    def test_posted_ledger_entry_cannot_be_edited_or_deleted(self):
        journal = post_journal(
            organization=self.organization,
            branch=self.branch,
            reference="JRN-002",
            lines=[
                {"account_code": "CASH", "currency": self.usd, "debit": "25", "credit": "0"},
                {"account_code": "CUSTOMER", "currency": self.usd, "debit": "0", "credit": "25"},
            ],
        )
        entry = journal.entries.first()
        entry.memo = "tamper attempt"
        with self.assertRaises(ValueError):
            entry.save()
        with self.assertRaises(ValueError):
            entry.delete()
