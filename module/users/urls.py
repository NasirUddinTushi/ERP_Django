from django.urls import path
from module.users.views import (
    RoleListCreateAPI, RoleDetailAPI, ResourceCatalogAPI,
    UserListCreateAPI, UserDetailAPI, MeAPI
)

urlpatterns = [
    # Roles
    path("roles/", RoleListCreateAPI.as_view()),
    path("roles/<int:pk>/", RoleDetailAPI.as_view()),
    path("resources/", ResourceCatalogAPI.as_view()),
    # Users
    path("", UserListCreateAPI.as_view()),
    path("<int:pk>/", UserDetailAPI.as_view()),
    path("me/", MeAPI.as_view()),
]
