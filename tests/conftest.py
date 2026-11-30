import os

import pytest
from pytest_metadata.plugin import metadata_key

from apps.library.models import Author, Book, BookCopy, Category, Publisher, User

PASSWORD = "Fixture-Library_2048"


@pytest.fixture
def reader(db):
    return User.objects.create_user(username="reader", email="reader@example.test", password=PASSWORD)


@pytest.fixture
def librarian(db):
    return User.objects.create_user(username="librarian", password=PASSWORD, role=User.Role.LIBRARIAN)


@pytest.fixture
def admin_account(db):
    return User.objects.create_user(username="admin-library", password=PASSWORD, role=User.Role.ADMIN)


@pytest.fixture
def book(db):
    category = Category.objects.create(name="Khoa học")
    publisher = Publisher.objects.create(name="Nhà xuất bản mẫu")
    book = Book.objects.create(code="B001", title="Thư viện số", isbn="9781234567890",
                               category=category, publisher=publisher, year=2024, shelf="A-01")
    book.authors.add(Author.objects.create(name="Tác giả mẫu"))
    BookCopy.objects.create(book=book, barcode="BC001")
    return book


@pytest.fixture
def book_payload(book):
    return {
        "code": "B002", "title": "Kỹ thuật phần mềm", "isbn": "9781234567891",
        "category": book.category_id, "publisher": book.publisher_id, "year": 2024,
        "shelf": "A-02", "authors": list(book.authors.values_list("pk", flat=True)),
    }


def pytest_configure(config):
    from datetime import datetime, timezone
    metadata = config.stash.get(metadata_key, {})
    metadata["Started (UTC)"] = datetime.now(timezone.utc).isoformat(timespec="seconds")


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    result = (yield).get_result()
    driver = item.funcargs.get("browser")
    if result.failed and driver is not None:
        import pytest_html
        extras = list(getattr(result, "extras", []))
        try:
            extras.append(pytest_html.extras.png(driver.get_screenshot_as_base64(), name="Ảnh khi lỗi"))
        except Exception:
            pass
        result.extras = extras


@pytest.fixture
def browser():
    if os.getenv("LIBRARY_RUN_E2E") != "1":
        pytest.skip("Đặt LIBRARY_RUN_E2E=1 để bật Chrome headless.")
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service

    options = webdriver.ChromeOptions()
    for argument in ("--headless=new", "--window-size=1400,1000", "--disable-dev-shm-usage"):
        options.add_argument(argument)
    if os.getenv("CHROME_BINARY"):
        options.binary_location = os.environ["CHROME_BINARY"]
    driver = webdriver.Chrome(service=Service(os.getenv("CHROMEDRIVER")), options=options)
    driver.set_page_load_timeout(25)
    try:
        yield driver
    finally:
        driver.quit()
