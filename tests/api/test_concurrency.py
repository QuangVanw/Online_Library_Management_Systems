from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.core.exceptions import ValidationError
from django.db import connection, connections

from apps.borrowing.services import request_loan, transition
from apps.library.models import BookCopy, Loan, User


@pytest.mark.django_db(transaction=True)
def test_concurrent_approval_allocates_last_copy_exactly_once(reader, librarian, book):
    if not connection.features.has_select_for_update:
        pytest.skip("Cần cơ sở dữ liệu hỗ trợ khóa bản ghi.")
    another = User.objects.create_user(username="another")
    first = request_loan(reader, book.pk)
    second = request_loan(another, book.pk)
    barrier = Barrier(2, timeout=10)

    def approve(pk):
        try:
            barrier.wait()
            return transition(librarian, pk, "approve").status
        except ValidationError as error:
            assert "khả dụng" in str(error)
            return "out-of-stock"
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(approve, [first.pk, second.pk]))
    assert sorted(results) == ["approved", "out-of-stock"]
    assert Loan.objects.filter(status=Loan.Status.APPROVED).count() == 1
    assert book.copies.get().status == BookCopy.Status.RESERVED
