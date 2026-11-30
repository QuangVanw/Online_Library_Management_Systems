from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.library.models import Author, Book, BookCopy, Category, Publisher
from apps.library.views import form_page, require_admin, require_staff

from .forms import BookForm, CopyForm


def catalog(query, include_archived=False):
    books = Book.objects.select_related("category", "publisher").prefetch_related("authors").annotate(
        total=Count("copies", distinct=True),
        available=Count("copies", filter=Q(copies__status=BookCopy.Status.AVAILABLE), distinct=True),
    )
    status = query.get("status")
    books = books.filter(archived=include_archived and status == "archived")
    if status == "available":
        books = books.filter(available__gt=0)
    elif status == "unavailable":
        books = books.filter(available=0)
    term = query.get("q", "").strip()
    if term:
        books = books.filter(Q(title__icontains=term) | Q(isbn__icontains=term))
    for parameter, field in (("author", "authors"), ("category", "category")):
        value = query.get(parameter, "")
        if value.isascii() and value.isdigit() and len(value) <= 18:
            books = books.filter(**{field: int(value)})
    return books.order_by("title", "pk")



@login_required
def books(request):
    return render(request, "books/books.html", {
        "page": Paginator(catalog(request.GET, request.user.library_staff), 12).get_page(request.GET.get("page")),
        "authors": Author.objects.all(), "categories": Category.objects.all(),
    })



@login_required
def book_detail(request, pk):
    queryset = Book.objects.all() if request.user.library_staff else Book.objects.filter(archived=False)
    book = get_object_or_404(queryset.prefetch_related("authors"), pk=pk)
    return render(request, "books/book.html", {
        "book": book, "available": book.copies.filter(status=BookCopy.Status.AVAILABLE).count(),
    })



@login_required
@transaction.atomic
def book_edit(request, pk=None):
    require_staff(request.user)
    queryset = Book.objects.select_for_update() if request.method == "POST" else Book.objects.all()
    book = get_object_or_404(queryset, pk=pk) if pk else None
    return form_page(request, BookForm, "Sửa sách" if book else "Thêm sách", book, "books")



@login_required
@require_POST
@transaction.atomic
def archive(request, pk):
    require_staff(request.user)
    book = get_object_or_404(Book.objects.select_for_update(), pk=pk)
    book.archived = not book.archived
    book.save(update_fields=["archived", "updated_at"])
    messages.success(request, "Đã cập nhật trạng thái đầu sách.")
    return redirect("books")



@login_required
@transaction.atomic
def copy_edit(request, pk=None):
    require_staff(request.user)
    copy = get_object_or_404(BookCopy, pk=pk) if pk else None
    if copy and request.method == "POST":
        Book.objects.select_for_update().get(pk=copy.book_id)
        copy = BookCopy.objects.select_for_update().get(pk=pk)
    return form_page(request, CopyForm, "Sửa bản sao" if copy else "Thêm bản sao", copy, "copies")



@login_required
def copies(request):
    require_staff(request.user)
    queryset = BookCopy.objects.select_related("book").order_by("barcode")
    q = request.GET.get("q", "").strip()
    if q:
        queryset = queryset.filter(Q(barcode__icontains=q) | Q(book__title__icontains=q))
    return render(request, "books/copies.html", {"page": Paginator(queryset, 20).get_page(request.GET.get("page"))})



@login_required
@require_POST
@transaction.atomic
def toggle_copy(request, pk):
    require_staff(request.user)
    copy = get_object_or_404(BookCopy, pk=pk)
    Book.objects.select_for_update().get(pk=copy.book_id)
    copy = BookCopy.objects.select_for_update().get(pk=pk)
    states = {BookCopy.Status.AVAILABLE: BookCopy.Status.RETIRED, BookCopy.Status.RETIRED: BookCopy.Status.AVAILABLE}
    if copy.status in states:
        copy.status = states[copy.status]
        copy.save(update_fields=["status"])
        messages.success(request, "Đã cập nhật bản sao.")
    else:
        messages.error(request, "Bản sao đang được sử dụng.")
    return redirect("copies")



RESOURCES = {"authors": (Author, "Tác giả"), "categories": (Category, "Thể loại"), "publishers": (Publisher, "Nhà xuất bản")}



@login_required
@require_POST
def resource_delete(request, kind, pk):
    require_admin(request.user)
    if kind not in RESOURCES:
        raise Http404
    model, _ = RESOURCES[kind]
    item = get_object_or_404(model, pk=pk)
    if kind == "authors" and item.book_set.exists():
        messages.error(request, "Tác giả đang được sử dụng trong danh mục sách.")
    else:
        try:
            item.delete()
        except ProtectedError:
            messages.error(request, "Danh mục đang được sử dụng trong đầu sách.")
        else:
            messages.success(request, "Đã xóa danh mục.")
    return redirect("resources", kind=kind)


@login_required
def resources(request, kind, pk=None):
    require_admin(request.user)
    if kind not in RESOURCES:
        raise Http404
    model, title = RESOURCES[kind]
    if pk is None:
        return render(request, "books/resources.html", {"title": title, "kind": kind, "items": model.objects.all()})
    item = get_object_or_404(model, pk=pk) if pk else None
    form = modelform_factory(model, fields=("name",))(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Đã lưu thay đổi.")
        return redirect("resources", kind=kind)
    return render(request, "form.html", {"form": form, "title": title})

