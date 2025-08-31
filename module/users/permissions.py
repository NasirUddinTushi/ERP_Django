from rest_framework.permissions import BasePermission, SAFE_METHODS

def has_resource_permission(user, resource, action):
    ur = getattr(user, "user_role", None)
    if user.is_superuser: return True
    if not ur or not ur.is_active: return False
    p = ur.role.permissions.filter(resource=resource).first()
    if not p: return False
    if action == "view": return p.can_view
    if action == "create": return p.can_create
    if action == "update": return p.can_update
    if action == "delete": return p.can_delete
    return False

class HasUsersAdminPermission(BasePermission):
    """Users module manage permission"""
    def has_permission(self, request, view):
        action = "view" if request.method in SAFE_METHODS else (
            "create" if request.method == "POST" else
            "update" if request.method in ("PUT","PATCH") else
            "delete"
        )
        return has_resource_permission(request.user, "users", action)
