from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.forms import modelform_factory
from django.shortcuts import get_object_or_404, redirect, render

from apps.library.models import ActivityLog, User
from apps.library.views import form_page, require_staff

from .forms import ProfileForm, RegisterForm


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return form_page(request, RegisterForm, "Đăng ký", destination="login")



@login_required
def profile(request):
    return form_page(request, ProfileForm, "Hồ sơ cá nhân", request.user)



@login_required
def users(request):
    require_staff(request.user)
    queryset = User.objects.order_by("username")
    if not request.user.library_admin:
        queryset = queryset.filter(role=User.Role.READER, is_superuser=False, is_staff=False)
    term = request.GET.get("q", "").strip()
    if term:
        queryset = queryset.filter(Q(username__icontains=term) | Q(email__icontains=term))
    return render(request, "accounts/users.html", {"page": Paginator(queryset, 20).get_page(request.GET.get("page"))})



@login_required
@transaction.atomic
def user_edit(request, pk):
    require_staff(request.user)
    queryset = User.objects.select_for_update().exclude(pk=request.user.pk).filter(is_superuser=False)
    if not request.user.is_superuser:
        queryset = queryset.filter(is_staff=False).exclude(role=User.Role.ADMIN)
    if not request.user.library_admin:
        queryset = queryset.filter(role=User.Role.READER)
    account = get_object_or_404(queryset, pk=pk)
    fields = ("first_name", "last_name", "is_active")
    if request.user.library_admin:
        fields += ("role",)
    return form_page(request, modelform_factory(User, fields=fields), f"Tài khoản {account.username}", account, "users")



@login_required
def activity(request):
    queryset = ActivityLog.objects.select_related("actor").order_by("-pk")
    if not request.user.library_admin:
        queryset = queryset.filter(actor=request.user)
    return render(request, "accounts/activity.html", {"page": Paginator(queryset, 20).get_page(request.GET.get("page"))})

