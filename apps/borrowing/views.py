from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.forms import modelform_factory
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.library.models import ActivityLog, Book, Fine, LibrarySettings, Loan
from apps.library.views import form_page, require_admin, require_staff

from .services import request_loan, transition


@login_required
def loans(request):
    queryset = Loan.objects.select_related("reader", "book", "copy", "fine").order_by("-pk")
    if not request.user.library_staff:
        queryset = queryset.filter(reader=request.user)
    term = request.GET.get("q", "").strip()
    if term:
        query = Q(book__title__icontains=term) | Q(reader__username__icontains=term)
        if term.isascii() and term.isdigit() and len(term) <= 18:
            query |= Q(pk=int(term))
        queryset = queryset.filter(query)
    status = request.GET.get("status")
    if status == "overdue":
        queryset = queryset.filter(status=Loan.Status.BORROWED, due_on__lt=timezone.localdate())
    elif status in Loan.Status.values:
        queryset = queryset.filter(status=status)
    return render(request, "borrowing/loans.html", {"page": Paginator(queryset, 20).get_page(request.GET.get("page")), "statuses": Loan.Status.choices})



@login_required
@require_POST
def loan_request(request, pk):
    get_object_or_404(Book, pk=pk)
    try:
        request_loan(request.user, pk)
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect("book", pk=pk)
    messages.success(request, "Đã gửi yêu cầu mượn.")
    return redirect("loans")



@login_required
@require_POST
def loan_action(request, pk, action):
    get_object_or_404(Loan, pk=pk)
    try:
        transition(request.user, pk, action)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "Đã cập nhật phiếu mượn.")
    return redirect("loans")



@login_required
@require_POST
@transaction.atomic
def pay_fine(request, pk):
    require_staff(request.user)
    fine = get_object_or_404(Fine, loan_id=pk)
    if Fine.objects.filter(pk=fine.pk, paid=False).update(paid=True):
        ActivityLog.objects.create(actor=request.user, action="Ghi nhận phí phạt", reference=str(pk))
    messages.success(request, "Đã ghi nhận thanh toán.")
    return redirect("loans")



@login_required
def policy(request):
    require_admin(request.user)
    return form_page(request, modelform_factory(LibrarySettings, exclude=()), "Quy định thư viện", LibrarySettings.current())

