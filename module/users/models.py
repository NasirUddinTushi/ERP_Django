from django.db import models
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()

RESOURCE_CHOICES = [
    ("dashboard", "Dashboard"),
    ("products", "Products"),
    ("purchase", "Purchase"),
    ("sales", "Sales"),
    ("accounting", "Accounting"),
    ("reports", "Reports"),
    ("inventory", "Inventory"),
    ("rma", "RMA"),
    ("users", "Users & Roles"),
]

class Role(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_system = models.BooleanField(default=False)  # system roles lock/delete-protected
    created_at = models.DateTimeField(default=timezone.now)

    def __str__(self): return self.name

class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    resource = models.CharField(max_length=30, choices=RESOURCE_CHOICES)
    can_view   = models.BooleanField(default=True)
    can_create = models.BooleanField(default=False)
    can_update = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)

    class Meta:
        unique_together = [("role", "resource")]

    def __str__(self):
        return f"{self.role.name} -> {self.resource}"

class UserRole(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="user_role")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="users")
    is_active = models.BooleanField(default=True)

    def __str__(self): return f"{self.user.username} → {self.role.name}"
