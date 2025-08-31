from django.contrib import admin
from unfold.admin import ModelAdmin
from module.users.models import Role, RolePermission, UserRole

class RolePermissionInline(admin.TabularInline):
    model = RolePermission
    extra = 0
    fields = ("resource","can_view","can_create","can_update","can_delete")

@admin.register(Role)
class RoleAdmin(ModelAdmin):
    list_display = ("id","name","is_system","description")
    search_fields = ("name",)
    inlines = [RolePermissionInline]

@admin.register(UserRole)
class UserRoleAdmin(ModelAdmin):
    list_display = ("user","role","is_active")
    list_filter  = ("is_active","role")
    search_fields = ("user__username","role__name")
