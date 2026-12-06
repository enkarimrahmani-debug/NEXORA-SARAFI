from django.contrib import admin
from .models import Branch, UserBranchAccess

@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "is_active")
    list_filter = ("organization", "is_active")
    search_fields = ("name", "code", "organization__name")
    readonly_fields = ("id", "created_at")

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(UserBranchAccess)
class UserBranchAccessAdmin(admin.ModelAdmin):
    list_display = ("membership", "branch", "granted_at")
    list_filter = ("branch__organization",)
    readonly_fields = ("id", "granted_at")
