from django.contrib import admin
from django.http import JsonResponse
from django.urls import path
from apps.organizations.api import my_context, organization_branches


def health_check(request):
    return JsonResponse({
        "project": "NEXORA SARAFI",
        "status": "ok",
        "message": "Backend is running",
    })


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
    path("api/me/context/", my_context, name="my-context"),
    path(
        "api/organizations/<uuid:organization_id>/branches/",
        organization_branches,
        name="organization-branches",
    ),
]
