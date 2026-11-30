from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render


def require_staff(user):
    if not user.library_staff:
        raise PermissionDenied



def require_admin(user):
    if not user.library_admin:
        raise PermissionDenied



def form_page(request, form_type, title, instance=None, destination="dashboard"):
    if request.method == "POST":
        form = form_type(request.POST, request.FILES, instance=instance)
    else:
        form = form_type(instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu thay đổi.")
        return redirect(destination)
    return render(request, "form.html", {"form": form, "title": title})

