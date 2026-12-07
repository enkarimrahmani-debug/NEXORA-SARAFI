from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from apps.organizations.models import Organization
from apps.branches.models import Branch
from apps.finance.models import Currency, LedgerEntry, LedgerJournal, Cashbox, ExchangeTransaction
from apps.finance.services import post_journal, post_exchange_transaction, reverse_exchange_transaction, verify_audit_chain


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
        with self.assertRaises(ValueError):
            type(entry).objects.filter(pk=entry.pk).update(memo="queryset tamper")
        with self.assertRaises(ValueError):
            type(entry).objects.filter(pk=entry.pk).delete()
        with self.assertRaises(ValueError):
            type(entry).objects.bulk_update([entry], ["memo"])


    def test_exchange_posting_and_reversal_create_opposite_journals(self):
        afn = Currency.objects.create(code="AFN", name="Afghan Afghani")
        usd_box = Cashbox.objects.create(
            organization=self.organization, branch=self.branch,
            code="USD-BOX", name="USD Box", currency=self.usd,
        )
        afn_box = Cashbox.objects.create(
            organization=self.organization, branch=self.branch,
            code="AFN-BOX", name="AFN Box", currency=afn,
        )
        post_journal(
            organization=self.organization, branch=self.branch,
            reference="OPEN-AFN-1",
            lines=[
                {"account_code": f"CASHBOX:{afn_box.id}", "currency": afn, "debit": "1000", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": afn, "debit": "0", "credit": "1000"},
            ],
        )
        txn = ExchangeTransaction.objects.create(
            organization=self.organization, branch=self.branch,
            reference="TX-POST-1", kind=ExchangeTransaction.Kind.BUY,
            from_currency=self.usd, to_currency=afn,
            from_cashbox=usd_box, to_cashbox=afn_box,
            from_amount="10", rate="70", to_amount="700",
            created_by=self.user,
        )
        posted, journal = post_exchange_transaction(
            transaction_id=txn.id, organization=self.organization, user=self.user,
        )
        self.assertEqual(posted.status, ExchangeTransaction.Status.POSTED)
        self.assertEqual(journal.entries.count(), 4)
        reversed_txn, reversal = reverse_exchange_transaction(
            transaction_id=txn.id, organization=self.organization,
            user=self.user, reason="Test correction",
        )
        self.assertEqual(reversed_txn.status, ExchangeTransaction.Status.REVERSED)
        self.assertEqual(reversal.entries.count(), 4)
        self.assertEqual(self.organization.audit_events.count(), 2)
        valid, invalid_id = verify_audit_chain(self.organization)
        self.assertTrue(valid)
        self.assertIsNone(invalid_id)
        first_event = self.organization.audit_events.order_by("sequence").first()
        with self.assertRaises(ValueError):
            type(first_event).objects.filter(pk=first_event.pk).update(payload={"tampered": True})
        with self.assertRaises(ValueError):
            type(first_event).objects.filter(pk=first_event.pk).delete()
        valid_after_mutation_attempt, invalid_after_mutation_attempt = verify_audit_chain(self.organization)
        self.assertTrue(valid_after_mutation_attempt)
        self.assertIsNone(invalid_after_mutation_attempt)
        original_totals = list(journal.entries.values_list("currency_id", "debit", "credit"))
        reversal_totals = list(reversal.entries.values_list("currency_id", "debit", "credit"))
        self.assertEqual(
            sorted((c, d, cr) for c, d, cr in original_totals),
            sorted((c, cr, d) for c, d, cr in reversal_totals),
        )


    def test_exchange_posting_rejects_insufficient_destination_balance(self):
        afn = Currency.objects.create(code="AFN", name="Afghan Afghani")
        usd_box = Cashbox.objects.create(
            organization=self.organization, branch=self.branch,
            code="USD-LOW", name="USD Low", currency=self.usd,
        )
        afn_box = Cashbox.objects.create(
            organization=self.organization, branch=self.branch,
            code="AFN-LOW", name="AFN Low", currency=afn,
        )
        post_journal(
            organization=self.organization, branch=self.branch,
            reference="OPEN-LOW-AFN",
            lines=[
                {"account_code": f"CASHBOX:{afn_box.id}", "currency": afn, "debit": "50", "credit": "0"},
                {"account_code": "OPENING_BALANCE", "currency": afn, "debit": "0", "credit": "50"},
            ],
        )
        txn = ExchangeTransaction.objects.create(
            organization=self.organization, branch=self.branch,
            reference="TX-LOW-1", kind=ExchangeTransaction.Kind.SELL,
            from_currency=self.usd, to_currency=afn,
            from_cashbox=usd_box, to_cashbox=afn_box,
            from_amount="1", rate="70", to_amount="70",
            created_by=self.user,
        )
        with self.assertRaisesMessage(ValueError, "Insufficient balance"):
            post_exchange_transaction(
                transaction_id=txn.id, organization=self.organization, user=self.user,
            )
        txn.refresh_from_db()
        self.assertEqual(txn.status, ExchangeTransaction.Status.DRAFT)
        self.assertFalse(LedgerJournal.objects.filter(source_transaction=txn).exists())
