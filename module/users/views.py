from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination

from module.users.models import Role, UserRole, RESOURCE_CHOICES
from module.users.serializers import (
    RoleSerializer, UserListSerializer, UserCreateSerializer, UserUpdateSerializer
)
from module.users.permissions import HasUsersAdminPermission

User = get_user_model()

def api_response(success=True, message="", data=None, status_code=200, **meta):
    body = {"success": success, "message": message, "data": data, "timestamp": timezone.now().isoformat()}
    if meta: body["meta"] = meta
    return Response(body, status=status_code)

class DefaultPaginator(PageNumberPagination):
    page_size = 30
    page_size_query_param = "page_size"
    max_page_size = 500

# ---------- Roles ----------
class RoleListCreateAPI(APIView):
    permission_classes = [IsAuthenticated, HasUsersAdminPermission]
    def get(self, request):
        roles = Role.objects.all().order_by("name")
        data = []
        for r in roles:
            data.append({
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "is_system": r.is_system,
                "users": r.users.count(),
                "permissions": [{"resource": p.resource, "can_view": p.can_view,
                                 "can_create": p.can_create, "can_update": p.can_update, "can_delete": p.can_delete}
                                for p in r.permissions.all().order_by("resource")]
            })
        return api_response(True, "Role list", data)

    def post(self, request):
        ser = RoleSerializer(data=request.data)
        if ser.is_valid():
            role = ser.save()
            return api_response(True, "Role created", {"id": role.id}, 201)
        return api_response(False, "Validation error", ser.errors, 400)

class RoleDetailAPI(APIView):
    permission_classes = [IsAuthenticated, HasUsersAdminPermission]
    def get(self, request, pk):
        r = Role.objects.filter(pk=pk).first()
        if not r: return api_response(False, "Role not found", 404)
        ser = RoleSerializer(r)
        return api_response(True, "Role detail", ser.data)

    def put(self, request, pk):  # full update
        r = Role.objects.filter(pk=pk).first()
        if not r: return api_response(False, "Role not found", 404)
        if r.is_system: return api_response(False, "System role cannot be edited.", 400)
        ser = RoleSerializer(r, data=request.data)
        if ser.is_valid():
            ser.save(); return api_response(True, "Role updated", ser.data)
        return api_response(False, "Validation error", ser.errors, 400)

    def patch(self, request, pk):
        r = Role.objects.filter(pk=pk).first()
        if not r: return api_response(False, "Role not found", 404)
        if r.is_system: return api_response(False, "System role cannot be edited.", 400)
        ser = RoleSerializer(r, data=request.data, partial=True)
        if ser.is_valid():
            ser.save(); return api_response(True, "Role updated", ser.data)
        return api_response(False, "Validation error", ser.errors, 400)

    def delete(self, request, pk):
        r = Role.objects.filter(pk=pk).first()
        if not r: return api_response(False, "Role not found", 404)
        if r.is_system: return api_response(False, "System role cannot be deleted.", 400)
        if r.users.exists(): return api_response(False, "Role is in use by users.", 400)
        r.delete(); return api_response(True, "Role deleted", None, 204)

class ResourceCatalogAPI(APIView):
    """UI-তে role permission সেট করার জন্য resource তালিকা"""
    permission_classes = [IsAuthenticated, HasUsersAdminPermission]
    def get(self, request):
        return api_response(True, "Resources", [{"code": c, "label": l} for c,l in RESOURCE_CHOICES])

# ---------- Users ----------
class UserListCreateAPI(APIView):
    permission_classes = [IsAuthenticated, HasUsersAdminPermission]
    def get(self, request):
        qs = User.objects.all().order_by("-date_joined")
        if s := request.GET.get("search"):
            qs = qs.filter(username__icontains=s) | qs.filter(email__icontains=s)  # simple OR
        pg = DefaultPaginator(); page = pg.paginate_queryset(qs, request, view=self)
        return pg.get_paginated_response({
            "success": True, "message": "User list",
            "data": UserListSerializer(page, many=True).data
        })

    def post(self, request):
        ser = UserCreateSerializer(data=request.data)
        if ser.is_valid():
            user = ser.save()
            return api_response(True, "User created", {"id": user.id}, 201)
        return api_response(False, "Validation error", ser.errors, 400)

class UserDetailAPI(APIView):
    permission_classes = [IsAuthenticated, HasUsersAdminPermission]
    def get(self, request, pk):
        u = User.objects.filter(pk=pk).first()
        if not u: return api_response(False, "User not found", 404)
        return api_response(True, "User detail", UserListSerializer(u).data)

    def patch(self, request, pk):
        u = User.objects.filter(pk=pk).first()
        if not u: return api_response(False, "User not found", 404)
        ser = UserUpdateSerializer(u, data=request.data, partial=True)
        if ser.is_valid():
            ser.save(); return api_response(True, "User updated", UserListSerializer(u).data)
        return api_response(False, "Validation error", ser.errors, 400)

    def delete(self, request, pk):
        u = User.objects.filter(pk=pk).first()
        if not u: return api_response(False, "User not found", 404)
        if u.is_superuser: return api_response(False, "Cannot delete superuser", 400)
        u.delete(); return api_response(True, "User deleted", None, 204)

class MeAPI(APIView):
    """Logged-in user profile"""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return api_response(True, "Me", UserListSerializer(request.user).data)
