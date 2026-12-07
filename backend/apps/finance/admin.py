from django.contrib import admin
from .models import Currency, ExchangeRate, Customer, BankAccount, BankReconciliation, Cashbox, ExchangeTransaction, LedgerJournal, LedgerEntry, AuditEvent


@admin.register(Currency)
class CurrencyAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "symbol", "is_active")
    search_fields = ("code", "name")


@admin.register(ExchangeRate)
class ExchangeRateAdmin(admin.ModelAdmin):
    list_display = ("organization", "branch", "base_currency", "quote_currency", "buy_rate", "sell_rate", "effective_at", "is_active")
    list_filter = ("organization", "is_active")

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return tuple(field.name for field in self.model._meta.fields)
        return ()


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("customer_no", "full_name", "phone", "organization", "status")
    search_fields = ("customer_no", "full_name", "phone", "national_id")
    list_filter = ("organization", "status")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ("code", "bank_name", "account_name", "organization", "branch", "currency", "is_active")
    list_filter = ("organization", "branch", "currency", "is_active")
    search_fields = ("code", "bank_name", "account_name", "account_number")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(BankReconciliation)
class BankReconciliationAdmin(admin.ModelAdmin):
    list_display = ("statement_date", "bank_account", "branch", "book_balance", "statement_balance", "difference", "status", "created_by", "approved_by")
    list_filter = ("organization", "branch", "status")
    readonly_fields = tuple(field.name for field in BankReconciliation._meta.fields)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Cashbox)
class CashboxAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "organization", "branch", "currency", "is_active")
    list_filter = ("organization", "branch", "is_active")

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(ExchangeTransaction)
class ExchangeTransactionAdmin(admin.ModelAdmin):
    list_display = ("reference", "kind", "organization", "branch", "from_amount", "from_currency", "to_amount", "to_currency", "status")
    list_filter = ("organization", "branch", "kind", "status")
    readonly_fields = ("id", "created_at", "posted_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(LedgerJournal)
class LedgerJournalAdmin(admin.ModelAdmin):
    list_display = ("reference", "organization", "branch", "status", "created_at", "posted_at")
    readonly_fields = ("id", "created_at", "posted_at")

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        return tuple(field.name for field in self.model._meta.fields)


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    list_display = ("journal", "branch", "account_code", "currency", "debit", "credit")
    readonly_fields = ("id", "created_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    list_display = ("sequence", "created_at", "organization", "branch", "actor", "action", "entity_type", "entity_id")
    list_filter = ("organization", "action", "entity_type")
    search_fields = ("entity_id", "event_hash", "previous_hash")
    readonly_fields = (
        "id", "organization", "branch", "actor", "sequence", "action", "entity_type",
        "entity_id", "payload", "previous_hash", "event_hash", "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
