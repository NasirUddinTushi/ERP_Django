from django.contrib.auth import get_user_model
from rest_framework import serializers
from module.users.models import Role, RolePermission, UserRole, RESOURCE_CHOICES

User = get_user_model()

class RolePermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = RolePermission
        fields = ("resource", "can_view", "can_create", "can_update", "can_delete")

class RoleSerializer(serializers.ModelSerializer):
    permissions = RolePermissionSerializer(many=True)

    class Meta:
        model = Role
        fields = ("id", "name", "description", "is_system", "permissions")

    def create(self, validated):
        perms = validated.pop("permissions", [])
        role = Role.objects.create(**validated)
        for p in perms:
            RolePermission.objects.create(role=role, **p)
        return role

    def update(self, instance, validated):
        perms = validated.pop("permissions", None)
        for k,v in validated.items():
            setattr(instance, k, v)
        instance.save()
        if perms is not None:
            instance.permissions.all().delete()
            for p in perms:
                RolePermission.objects.create(role=instance, **p)
        return instance

class UserListSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ("id","username","first_name","last_name","email",
                  "is_active","is_staff","is_superuser","last_login","date_joined","role")

    def get_role(self, obj):
        ur = getattr(obj, "user_role", None)
        if not ur: return None
        return {"id": ur.role_id, "name": ur.role.name, "is_active": ur.is_active}

class UserCreateSerializer(serializers.Serializer):
    username = serializers.CharField()
    email = serializers.EmailField(required=False, allow_blank=True)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name  = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(write_only=True)
    role_id  = serializers.IntegerField(required=False, allow_null=True)
    is_staff = serializers.BooleanField(default=False)
    is_active = serializers.BooleanField(default=True)

    def create(self, validated):
        role_id = validated.pop("role_id", None)
        password = validated.pop("password")
        user = User.objects.create(**validated)
        user.set_password(password); user.save()
        if role_id:
            UserRole.objects.create(user=user, role_id=role_id, is_active=True)
        return user

class UserUpdateSerializer(serializers.Serializer):
    email = serializers.EmailField(required=False, allow_blank=True)
    first_name = serializers.CharField(required=False, allow_blank=True)
    last_name  = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False)
    is_staff  = serializers.BooleanField(required=False)
    role_id   = serializers.IntegerField(required=False, allow_null=True)
    password  = serializers.CharField(write_only=True, required=False)

    def update(self, instance, validated):
        role_id = validated.pop("role_id", None)
        password = validated.pop("password", None)
        for k,v in validated.items():
            setattr(instance, k, v)
        if password:
            instance.set_password(password)
        instance.save()

        ur = getattr(instance, "user_role", None)
        if role_id is not None:
            if ur: ur.role_id = role_id; ur.save()
            else:  UserRole.objects.create(user=instance, role_id=role_id)
        return instance
