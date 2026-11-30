from datetime import timedelta

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from apps.accounts.forms import RegisterForm
from apps.books.forms import BookForm
from apps.library.models import BookCopy, LibrarySettings, Loan, User
from apps.borrowing.services import calculate_fine, request_loan, transition


def test_book_form_valid(book_payload):
    assert BookForm(book_payload).is_valid()


@pytest.mark.parametrize(("field", "value"), [("isbn", "123"), ("year", 0), ("year", 9999), ("title", "")])
def test_invalid_book_field(book_payload, field, value):
    form = BookForm({**book_payload, field: value})
    assert not form.is_valid()
    assert field in form.errors


def test_duplicate_isbn(book, book_payload):
    form = BookForm({**book_payload, "isbn": book.isbn})
    assert not form.is_valid()
    assert "isbn" in form.errors


def test_registration_hashes_password(db):
    password = "Reader-Fixture_8234"
    form = RegisterForm({"username": "new-reader", "email": "new@example.test", "password1": password, "password2": password})
    assert form.is_valid(), form.errors
    user = form.save()
    assert user.role == User.Role.READER
    assert user.password != password and user.check_password(password)


@pytest.mark.parametrize(("field", "value"), [("username", "reader"), ("email", "READER@example.test"), ("password2", "wrong")])
def test_registration_rejects_invalid_input(reader, field, value):
    fields = {"username": "new-reader", "email": "new@example.test", "password1": "Reader-Fixture_8234", "password2": "Reader-Fixture_8234"}
    form = RegisterForm({**fields, field: value})
    assert not form.is_valid()
    assert field in form.errors


@pytest.mark.parametrize(("days", "amount"), [(-1, 0), (0, 0), (3, 6000)])
def test_fine(days, amount):
    today = timezone.localdate()
    assert calculate_fine(today, today + timedelta(days=days), 2000) == amount


def test_pending_does_not_allocate(reader, book):
    loan = request_loan(reader, book.pk)
    assert loan.copy_id is None
    assert book.copies.get().status == BookCopy.Status.AVAILABLE


def test_duplicate_active_request(reader, book):
    request_loan(reader, book.pk)
    with pytest.raises(ValidationError, match="đang xử lý"):
        request_loan(reader, book.pk)


def test_pending_counts_against_limit(reader, book, book_payload):
    policy = LibrarySettings.current()
    policy.max_books = 1
    policy.save()
    request_loan(reader, book.pk)
    second = BookForm(book_payload).save()
    BookCopy.objects.create(book=second, barcode="BC002")
    with pytest.raises(ValidationError, match="giới hạn"):
        request_loan(reader, second.pk)


def test_locked_reader_cannot_borrow(reader, book):
    reader.is_active = False
    reader.save()
    with pytest.raises(ValidationError, match="không đủ điều kiện"):
        request_loan(reader, book.pk)


@pytest.fixture
def borrowed(reader, librarian, book):
    loan = request_loan(reader, book.pk)
    transition(librarian, loan.pk, "approve")
    return transition(librarian, loan.pk, "handover")


def test_renewal_updates_due_date(borrowed, reader):
    renewed = transition(reader, borrowed.pk, "renew")
    assert renewed.due_on == borrowed.due_on + timedelta(days=7)
    assert renewed.renewals == 1


def test_renewal_limit(borrowed, reader):
    transition(reader, borrowed.pk, "renew")
    with pytest.raises(ValidationError, match="gia hạn"):
        transition(reader, borrowed.pk, "renew")


def test_overdue_cannot_renew(borrowed, reader):
    Loan.objects.filter(pk=borrowed.pk).update(due_on=timezone.localdate() - timedelta(days=1))
    with pytest.raises(ValidationError, match="gia hạn"):
        transition(reader, borrowed.pk, "renew")


def test_return_assesses_fine_and_releases_copy(borrowed, librarian):
    Loan.objects.filter(pk=borrowed.pk).update(due_on=timezone.localdate() - timedelta(days=3))
    returned = transition(librarian, borrowed.pk, "return")
    assert returned.fine.amount == 6000
    assert returned.overdue
    assert returned.status == Loan.Status.RETURNED
    assert BookCopy.objects.get(pk=returned.copy_id).status == BookCopy.Status.AVAILABLE


@pytest.mark.parametrize("action", ["handover", "return", "renew"])
def test_invalid_transition(reader, librarian, book, action):
    loan = request_loan(reader, book.pk)
    with pytest.raises(ValidationError, match="trạng thái"):
        transition(reader if action == "renew" else librarian, loan.pk, action)


def test_reader_cannot_approve(reader, book):
    loan = request_loan(reader, book.pk)
    with pytest.raises(PermissionDenied):
        transition(reader, loan.pk, "approve")


def test_cancelling_approved_releases_copy(reader, librarian, book):
    loan = request_loan(reader, book.pk)
    transition(librarian, loan.pk, "approve")
    assert transition(reader, loan.pk, "cancel").status == Loan.Status.CANCELLED
    assert book.copies.get().status == BookCopy.Status.AVAILABLE


def test_only_one_request_gets_last_copy(reader, librarian, book):
    another = User.objects.create_user(username="another")
    first = request_loan(reader, book.pk)
    second = request_loan(another, book.pk)
    transition(librarian, first.pk, "approve")
    with pytest.raises(ValidationError, match="khả dụng"):
        transition(librarian, second.pk, "approve")
