from django.contrib import admin
from django.http import JsonResponse
from django.urls import path

def health_check(request):
    return JsonResponse({
        "project": "NEXORA SARAFI",
        "status": "ok",
        "message": "Backend is running"
    })

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health-check"),
]
