from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from apps.library.models import ActivityLog, Book, BookCopy, Fine, LibrarySettings, Loan, Notification, User

Status = Loan.Status
CopyStatus = BookCopy.Status
ACTIVE = (Status.APPROVED, Status.BORROWED)
TRANSITIONS = {
    "approve": (Status.PENDING, Status.APPROVED),
    "reject": (Status.PENDING, Status.REJECTED),
    "handover": (Status.APPROVED, Status.BORROWED),
    "return": (Status.BORROWED, Status.RETURNED),
    "renew": (Status.BORROWED, Status.BORROWED),
}


def check_reader(reader, policy, include_pending=False):
    if not reader.is_active or reader.role != User.Role.READER or reader.library_staff:
        raise ValidationError("Tài khoản độc giả không đủ điều kiện.")
    statuses = (*ACTIVE, Status.PENDING) if include_pending else ACTIVE
    if reader.loans.filter(status__in=statuses).count() >= policy.max_books:
        raise ValidationError("Đã đạt giới hạn mượn sách.")
    if reader.loans.filter(status=Status.BORROWED, due_on__lt=timezone.localdate()).exists():
        raise ValidationError("Bạn có sách quá hạn.")


def calculate_fine(due_on, returned_on, daily_fine):
    return max(0, (returned_on - due_on).days) * daily_fine


@transaction.atomic
def request_loan(actor, book_id):
    reader = User.objects.select_for_update().get(pk=actor.pk)
    book = Book.objects.select_for_update().get(pk=book_id)
    check_reader(reader, LibrarySettings.current(), include_pending=True)
    if book.archived or not book.copies.filter(status=CopyStatus.AVAILABLE).exists():
        raise ValidationError("Sách hiện không khả dụng.")
    if reader.loans.filter(book=book, status__in=(*ACTIVE, Status.PENDING)).exists():
        raise ValidationError("Bạn đã có phiếu đang xử lý cho sách này.")
    loan = Loan.objects.create(reader=reader, book=book)
    ActivityLog.objects.create(actor=actor, action="Gửi yêu cầu mượn", reference=str(loan.pk))
    return loan


@transaction.atomic
def transition(actor, loan_id, action):
    reference = Loan.objects.only("reader_id", "book_id").get(pk=loan_id)
    reader = User.objects.select_for_update().get(pk=reference.reader_id)
    book = Book.objects.select_for_update().get(pk=reference.book_id)
    loan = Loan.objects.select_for_update().get(pk=loan_id)
    owner = actor.pk == reader.pk
    if not actor.is_active or (action == "renew" and not owner):
        raise PermissionDenied
    if action == "cancel":
        if not (owner or actor.library_staff):
            raise PermissionDenied
        if loan.status not in (Status.PENDING, Status.APPROVED):
            raise ValidationError("Không thể hủy phiếu này.")
        new_status = Status.CANCELLED
    else:
        if not actor.library_staff and action != "renew":
            raise PermissionDenied
        if action not in TRANSITIONS or TRANSITIONS[action][0] != loan.status:
            raise ValidationError("Thao tác không phù hợp với trạng thái phiếu.")
        new_status = TRANSITIONS[action][1]
    policy = LibrarySettings.current()
    today = timezone.localdate()
    if action == "approve":
        check_reader(reader, policy)
        copy = book.copies.select_for_update().filter(status=CopyStatus.AVAILABLE).order_by("pk").first()
        if book.archived or copy is None:
            raise ValidationError("Sách hiện không khả dụng.")
        copy.status = CopyStatus.RESERVED
        copy.save(update_fields=["status"])
        loan.copy = copy
    elif action == "handover":
        if not reader.is_active:
            raise ValidationError("Tài khoản đã bị khóa.")
        BookCopy.objects.filter(pk=loan.copy_id).update(status=CopyStatus.BORROWED)
        loan.borrowed_at = timezone.now()
        loan.due_on = today + timedelta(days=policy.loan_days)
    elif action == "return":
        BookCopy.objects.filter(pk=loan.copy_id).update(status=CopyStatus.AVAILABLE)
        loan.returned_on = today
        amount = calculate_fine(loan.due_on, today, policy.daily_fine)
        if amount:
            Fine.objects.create(loan=loan, amount=amount)
    elif action == "cancel" and loan.copy_id:
        BookCopy.objects.filter(pk=loan.copy_id).update(status=CopyStatus.AVAILABLE)
    elif action == "renew":
        if not reader.is_active or loan.overdue or loan.renewals >= policy.max_renewals:
            raise ValidationError("Phiếu không đủ điều kiện gia hạn.")
        if Loan.objects.filter(book=book, status=Status.PENDING).exclude(reader=reader).exists():
            raise ValidationError("Sách có độc giả khác đang chờ mượn.")
        loan.renewals += 1
        loan.due_on += timedelta(days=policy.renewal_days)
    loan.status = new_status
    loan.save()
    label = "Đã gia hạn" if action == "renew" else loan.get_status_display()
    Notification.objects.create(reader=reader, message=f"Phiếu #{loan.pk}: {label}")
    ActivityLog.objects.create(actor=actor, action=label, reference=str(loan.pk))
    return loan
