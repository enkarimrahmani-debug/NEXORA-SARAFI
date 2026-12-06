from django.core.exceptions import PermissionDenied
from .models import OrganizationMembership

def get_active_membership(user, organization_id):
    """Return the signed-in user's active membership in the requested tenant."""
    if not user or not user.is_authenticated:
        raise PermissionDenied("Authentication required.")
    try:
        return OrganizationMembership.objects.select_related("organization").get(
            user=user, organization_id=organization_id, status=OrganizationMembership.Status.ACTIVE
        )
    except OrganizationMembership.DoesNotExist:
        raise PermissionDenied("You do not have access to this organization.")

def organization_queryset(queryset, organization_id):
    """Mandatory tenant filter helper for organization-owned querysets."""
    return queryset.filter(organization_id=organization_id)
