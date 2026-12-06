from django.contrib import admin
from .models import MembershipRole, Permission, Role, RolePermission

@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "organization", "is_system")
    list_filter = ("organization", "is_system")
    search_fields = ("name", "code", "organization__name")

@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ("code", "description")
    search_fields = ("code", "description")

admin.site.register(RolePermission)
admin.site.register(MembershipRole)
