from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User
@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("QuizMaster", {"fields": ("display_name","avatar","language","xp","coins","bio")}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("QuizMaster", {"fields": ("display_name","avatar","language")}),)
from django.contrib import admin
from .models import (
    FriendRequest,
    GameInvite,
    MascotItem,
    UserMascotEquipped,
    UserMascotInventory,
    UserProfile,
)


@admin.register(MascotItem)
class MascotItemAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "xp_price", "is_premium", "is_active")
    list_filter = ("category", "is_premium", "is_active")
    list_editable = ("xp_price", "is_premium", "is_active")
    search_fields = ("name", "key")


def _safe_register(model):
    if not admin.site.is_registered(model):
        admin.site.register(model)


for _model in (
    UserProfile,
    FriendRequest,
    GameInvite,
    UserMascotInventory,
    UserMascotEquipped,
):
    _safe_register(_model)