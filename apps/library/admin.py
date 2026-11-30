from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ActivityLog, Author, Book, BookCopy, Category, Fine, LibrarySettings, Loan, Notification, Publisher, User


@admin.register(User)
class LibraryUserAdmin(UserAdmin):
    fieldsets = (*UserAdmin.fieldsets, ("Thư viện", {"fields": ("role",)}))
    add_fieldsets = (*UserAdmin.add_fieldsets, ("Thư viện", {"fields": ("role",)}))


for model in (Author, Category, Publisher):
    admin.site.register(model)


class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


for model in (ActivityLog, Book, BookCopy, Fine, LibrarySettings, Loan, Notification):
    admin.site.register(model, ReadOnlyAdmin)
