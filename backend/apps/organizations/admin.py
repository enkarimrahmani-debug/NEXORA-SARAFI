from django.contrib import admin
from .models import Organization, OrganizationMembership

@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "legal_name", "slug")
    readonly_fields = ("id", "created_at", "updated_at")

@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ("organization", "user", "status", "is_primary_admin", "created_at")
    list_filter = ("status", "is_primary_admin")
    search_fields = ("organization__name", "user__username", "user__email")
    readonly_fields = ("id", "created_at")

    def has_delete_permission(self, request, obj=None):
        return False
