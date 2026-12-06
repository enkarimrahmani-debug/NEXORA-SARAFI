from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from apps.organizations.api import my_context, organization_branches
from apps.accounts.auth_api import csrf_token, current_user, session_login, session_logout\nfrom apps.organizations.api import my_permissions


def health_check(request):
    return JsonResponse({
        "project": "NEXORA SARAFI",
        "status": "ok",
        "message": "Backend is running",
    })


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/auth/csrf/", csrf_token, name="csrf-token"),
    path("api/auth/login/", session_login, name="session-login"),
    path("api/auth/me/", current_user, name="current-user"),
    path("api/auth/logout/", session_logout, name="session-logout"),
    path("api/me/context/", my_context, name="my-context"),\n    path("api/me/permissions/", my_permissions, name="my-permissions"),
    path(
        "api/organizations/<uuid:organization_id>/branches/",
        organization_branches,
        name="organization-branches",
    ),
]
