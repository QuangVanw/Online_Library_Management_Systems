import pytest
from django.urls import reverse
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as condition
from selenium.webdriver.support.ui import WebDriverWait

from apps.library.models import BookCopy, Loan

pytestmark = [pytest.mark.e2e, pytest.mark.django_db(transaction=True)]


def test_reader_to_librarian_workflow(browser, live_server, reader, librarian, book):
    wait = WebDriverWait(browser, 20)

    def locator(key):
        return By.CSS_SELECTOR, f'[data-testid="{key}"]'

    def click(key):
        wait.until(condition.element_to_be_clickable(locator(key))).click()

    def login_as(user):
        browser.get(live_server.url + reverse("login"))
        wait.until(condition.visibility_of_element_located((By.ID, "id_username"))).send_keys(user.username)
        browser.find_element(By.ID, "id_password").send_keys("Fixture-Library_2048")
        click("login")
        wait.until(condition.visibility_of_element_located(locator("logout")))

    login_as(reader)
    wait.until(condition.visibility_of_element_located(locator("book-search"))).send_keys(book.isbn)
    click("search-submit")
    click(f"book-{book.pk}")
    assert wait.until(condition.visibility_of_element_located(locator("book-title"))).text == book.title
    click("borrow-request")
    wait.until(condition.url_contains(reverse("loans")))
    loan = Loan.objects.get(reader=reader)
    assert wait.until(condition.text_to_be_present_in_element(locator(f"status-{loan.pk}"), "Chờ duyệt"))
    click("logout")
    wait.until(condition.visibility_of_element_located(locator("login")))

    login_as(librarian)
    wait.until(condition.visibility_of_element_located(locator("dashboard")))
    browser.get(live_server.url + reverse("loans"))
    for action, label in [("approve", "Đã duyệt"), ("handover", "Đang mượn"), ("return", "Đã trả")]:
        click(f"{action}-{loan.pk}")
        wait.until(condition.text_to_be_present_in_element(locator(f"status-{loan.pk}"), label))
    assert book.copies.get().status == BookCopy.Status.AVAILABLE
