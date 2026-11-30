import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.library.models import Book, BookCopy, Loan, User
from apps.borrowing.services import request_loan

pytestmark = pytest.mark.django_db


@pytest.fixture
def api():
    return APIClient()


@pytest.mark.parametrize(("password", "status"), [("Fixture-Library_2048", 200), ("wrong", 400)])
def test_login(api, reader, password, status):
    response = api.post(reverse("api-login"), {"username": reader.username, "password": password})
    assert response.status_code == status
    assert ("_auth_user_id" in api.session) == (status == 200)


def test_login_requires_csrf(reader):
    api = APIClient(enforce_csrf_checks=True)
    assert api.post(reverse("api-login"), {"username": reader.username, "password": "Fixture-Library_2048"}).status_code == 403


def test_anonymous_api_access(api):
    assert api.get(reverse("api-books-list")).status_code == 403


def test_reader_cannot_create_book(api, reader, book_payload):
    api.force_authenticate(reader)
    assert api.post(reverse("api-books-list"), book_payload, format="json").status_code == 403


def test_create_book(api, librarian, book_payload):
    api.force_authenticate(librarian)
    response = api.post(reverse("api-books-list"), book_payload, format="json")
    assert response.status_code == 201, response.data
    assert Book.objects.get(pk=response.data["id"]).title == book_payload["title"]


def test_update_book(api, librarian, book):
    api.force_authenticate(librarian)
    response = api.patch(reverse("api-books-detail", args=[book.pk]), {"title": "Tên mới"})
    assert response.status_code == 200
    book.refresh_from_db()
    assert book.title == "Tên mới"


@pytest.mark.parametrize("query", ["Thư viện", "9781234567890", "missing"])
def test_search(api, reader, book, query):
    api.force_authenticate(reader)
    response = api.get(reverse("api-books-list"), {"q": query})
    assert response.status_code == 200
    assert [row["id"] for row in response.data] == ([] if query == "missing" else [book.pk])


def test_request_loan(api, reader, book):
    api.force_authenticate(reader)
    response = api.post(reverse("api-loans-list"), {"book": book.pk})
    assert response.status_code == 201
    assert response.data["status"] == Loan.Status.PENDING
    assert response.data["copy"] is None


def test_cannot_request_out_of_stock(api, reader, book):
    book.copies.update(status=BookCopy.Status.RETIRED)
    api.force_authenticate(reader)
    response = api.post(reverse("api-loans-list"), {"book": book.pk})
    assert response.status_code == 400
    assert not Loan.objects.exists()


def test_approve_handover_and_return(api, reader, librarian, book):
    loan = request_loan(reader, book.pk)
    api.force_authenticate(librarian)
    endpoint = reverse("api-loans-apply-transition", args=[loan.pk])
    for action, expected in [("approve", Loan.Status.APPROVED), ("handover", Loan.Status.BORROWED), ("return", Loan.Status.RETURNED)]:
        response = api.post(endpoint, {"action": action})
        assert response.status_code == 200, response.data
        assert response.data["status"] == expected
    assert book.copies.get().status == BookCopy.Status.AVAILABLE


@pytest.mark.parametrize("operation", ["return", "invalid", "handover"])
def test_invalid_action(api, reader, librarian, book, operation):
    loan = request_loan(reader, book.pk)
    api.force_authenticate(librarian)
    response = api.post(reverse("api-loans-apply-transition", args=[loan.pk]), {"action": operation})
    assert response.status_code == 400
    loan.refresh_from_db()
    assert loan.status == Loan.Status.PENDING


def test_other_reader_cannot_view_loan(api, reader, book):
    loan = request_loan(reader, book.pk)
    api.force_authenticate(User.objects.create_user(username="other"))
    assert api.get(reverse("api-loans-detail", args=[loan.pk])).status_code == 404


def test_testing_dashboard_requires_admin(client, librarian, admin_account):
    client.force_login(librarian)
    assert client.get(reverse("testing")).status_code == 403
    client.force_login(admin_account)
    assert client.get(reverse("testing")).status_code == 200


def test_dashboard_book_pages_render(client, librarian, book):
    client.force_login(librarian)
    for name, args in [("dashboard", []), ("books", []), ("book", [book.pk]), ("copies", []), ("loans", []), ("users", []), ("profile", []), ("activity", [])]:
        assert client.get(reverse(name, args=args)).status_code == 200, name
