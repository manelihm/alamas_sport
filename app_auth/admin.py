from django import forms
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField
from django.contrib.auth.models import Group

from app_auth.models import User, UserProfile


class SuperAdminOnlyMixin:
    def has_module_permission(self, request):
        return request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class UserCreationAdminForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput,
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput,
    )

    class Meta:
        model = User
        fields = (
            "phone_number",
            "role",
            "status",
            "is_active",
            "is_phone_verified",
        )

    def clean_password2(self):
        password1 = self.cleaned_data.get("password1")
        password2 = self.cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Passwords do not match.")

        return password2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])

        if commit:
            user.save()
            self.save_m2m()

        return user


class UserChangeAdminForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField()

    class Meta:
        model = User
        fields = (
            "phone_number",
            "password",
            "role",
            "status",
            "is_active",
            "is_phone_verified",
            "date_joined",
            "last_login_at",
        )

    def clean_password(self):
        return self.initial["password"]


class UserProfileInline(admin.StackedInline):
    model = UserProfile
    extra = 1
    max_num = 1
    can_delete = False
    fields = (
        "first_name",
        "last_name",
        "gender",
        "birth_date",
        "image",
    )
    def has_view_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            or request.user.role == "admin"
        )

    def has_add_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            or request.user.role == "admin"
        )

    def has_change_permission(self, request, obj=None):
        return (
            request.user.is_superuser
            or request.user.role == "admin"
        )

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeAdminForm
    add_form = UserCreationAdminForm

    inlines = [UserProfileInline]

    list_display = (
        "phone_number",
        "get_first_name",
        "get_last_name",
        "role",
        "status",
        "is_active",
    )

    list_filter = (
        "role",
        "status",
        "is_active",
        "is_phone_verified",
    )

    search_fields = (
        "phone_number",
        "profile__first_name",
        "profile__last_name",
    )

    ordering = ("-date_joined",)

    readonly_fields = (
        "date_joined",
        "last_login_at",
    )

    fieldsets = (
        ("Account", {
            "fields": (
                "phone_number",
                "password",
            )
        }),
        ("Role and status", {
            "fields": (
                "role",
                "status",
                "is_active",
                "is_phone_verified",
            )
        }),
        ("Dates", {
            "fields": (
                "date_joined",
                "last_login_at",
            )
        }),
    )

    add_fieldsets = (
        ("Account", {
            "classes": ("wide",),
            "fields": (
                "phone_number",
                "password1",
                "password2",
            )
        }),
        ("Role and status", {
            "fields": (
                "role",
                "status",
                "is_active",
                "is_phone_verified",
            )
        }),
    )

    def get_first_name(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.first_name if profile else ""

    get_first_name.short_description = "First name"

    def get_last_name(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.last_name if profile else ""

    get_last_name.short_description = "Last name"

    def get_queryset(self, request):
        queryset = super().get_queryset(request).select_related("profile")

        if request.user.is_superuser:
            return queryset

        return queryset.filter(role="user")

    def get_list_display(self, request):
        if request.user.is_superuser:
            return super().get_list_display(request)

        return (
            "get_first_name",
            "get_last_name",
            "get_profile_gender",
            "status",
            "is_active",
        )

    def get_profile_gender(self, obj):
        profile = getattr(obj, "profile", None)
        return profile.get_gender_display() if profile else ""

    get_profile_gender.short_description = "Gender"

    def get_list_filter(self, request):
        if request.user.is_superuser:
            return super().get_list_filter(request)

        return (
            "status",
            "is_active",
            "profile__gender",
        )

    def get_search_fields(self, request):
        if request.user.is_superuser:
            return super().get_search_fields(request)

        return (
            "profile__first_name",
            "profile__last_name",
        )

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            if obj is None:
                return self.add_fieldsets
            return self.fieldsets

        return ()

    def get_form(self, request, obj=None, **kwargs):
        if request.user.is_superuser:
            return super().get_form(request, obj, **kwargs)

        kwargs["fields"] = []
        return super().get_form(request, obj, **kwargs)

    def has_module_permission(self, request):
        return (
            request.user.is_superuser
            or (
                request.user.is_staff
                and request.user.role == "admin"
            )
        )

    def has_view_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True

        return (
            request.user.is_staff
            and request.user.role == "admin"
            and (obj is None or obj.role == "user")
        )

    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser:
            return True

        return (
            request.user.is_staff
            and request.user.role == "admin"
            and (obj is None or obj.role == "user")
        )

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


admin.site.unregister(Group)


@admin.register(Group)
class GroupAdmin(SuperAdminOnlyMixin, admin.ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)
    filter_horizontal = ("permissions",)