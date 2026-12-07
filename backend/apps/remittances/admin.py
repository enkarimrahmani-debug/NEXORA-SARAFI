from django.contrib import admin

from apps.remittances.models import Agent, AgentSettlement, Remittance


@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "organization", "branch", "is_active")
    list_filter = ("organization", "branch", "is_active")
    search_fields = ("code", "name", "phone")
    readonly_fields = ("id", "created_at")


@admin.register(Remittance)
class RemittanceAdmin(admin.ModelAdmin):
    list_display = ("reference", "organization", "origin_branch", "destination_branch", "amount", "currency", "status", "created_at")
    list_filter = ("organization", "status", "currency")
    search_fields = ("reference", "sender_name", "receiver_name", "receiver_phone")
    readonly_fields = ("id", "created_at", "approved_at", "paid_at")


@admin.register(AgentSettlement)
class AgentSettlementAdmin(admin.ModelAdmin):
    list_display = ("reference", "organization", "agent", "branch", "amount", "currency", "status", "created_at")
    list_filter = ("organization", "status", "currency")
    search_fields = ("reference", "agent__name", "agent__code")
    readonly_fields = ("id", "created_at", "approved_at")
