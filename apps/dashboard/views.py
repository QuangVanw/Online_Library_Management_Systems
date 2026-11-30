from datetime import datetime

from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone

from apps.library.models import Book, BookCopy, Loan, User


@login_required
def dashboard(request):
    if not request.user.library_staff:
        return redirect("books")
    books = Book.objects.filter(archived=False)
    copies = BookCopy.objects.filter(book__archived=False)
    loans = Loan.objects.filter(borrowed_at__isnull=False)
    today = timezone.localdate()
    month_index = today.year * 12 + today.month - 1
    boundaries = [
        timezone.make_aware(datetime(index // 12, index % 12 + 1, 1))
        for index in range(month_index - 11, month_index + 2)
    ]
    monthly = loans.aggregate(**{
        f"month_{index}": Count("pk", filter=Q(borrowed_at__gte=start, borrowed_at__lt=end))
        for index, (start, end) in enumerate(zip(boundaries, boundaries[1:]))
    })
    top = loans.values("book_id", "book__title").annotate(total=Count("pk")).order_by("-total", "book__title", "book_id")[:10]
    return render(request, "dashboard/dashboard.html", {
        "stats": [
            ("Đầu sách", books.count()), ("Bản sao", copies.count()),
            ("Độc giả", User.objects.filter(role=User.Role.READER, is_superuser=False).count()),
            ("Đang mượn", loans.filter(status=Loan.Status.BORROWED).count()),
            ("Khả dụng", copies.filter(status=BookCopy.Status.AVAILABLE).count()),
            ("Quá hạn", loans.filter(status=Loan.Status.BORROWED, due_on__lt=timezone.localdate()).count()),
        ],
        "recent": loans.select_related("reader", "book").order_by("-borrowed_at")[:8],
        "monthly": {"labels": [month.strftime("%m/%Y") for month in boundaries[:-1]], "values": list(monthly.values())},
        "top": {"labels": [row["book__title"] for row in top], "values": [row["total"] for row in top]},
    })

