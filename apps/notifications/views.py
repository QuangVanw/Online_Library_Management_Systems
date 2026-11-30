from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.library.models import Notification


@login_required
def notifications(request):
    query = Notification.objects.filter(reader=request.user)
    if request.method == "POST":
        query.filter(read_at__isnull=True).update(read_at=timezone.now())
        return redirect("notifications")
    return render(request, "notifications/notifications.html", {"page": Paginator(query.order_by("-pk"), 20).get_page(request.GET.get("page"))})

