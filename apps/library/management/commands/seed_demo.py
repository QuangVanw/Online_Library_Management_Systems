import os
from datetime import timedelta
from getpass import getpass

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from ...models import Author, Book, BookCopy, Category, Loan, Notification, Publisher, User
from apps.borrowing.services import request_loan, transition


class Command(BaseCommand):
    help = "Khởi tạo dữ liệu demo cho môi trường phát triển."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Chỉ được tạo dữ liệu demo khi DJANGO_DEBUG=1.")
        if User.objects.filter(username="demo-admin").exists():
            self.stdout.write("Dữ liệu demo đã được tạo.")
            return
        password = os.getenv("DEMO_PASSWORD") or getpass("Mật khẩu tài khoản demo: ")
        try:
            validate_password(password)
        except ValidationError as error:
            raise CommandError(" ".join(error.messages)) from error
        with transaction.atomic():
            self.populate(password)
        self.stdout.write(self.style.SUCCESS("Đã tạo demo-admin, demo-librarian01–02 và demo-reader01–10."))

    def populate(self, password):
        def account(username, role):
            return User.objects.create_user(username, f"{username}@example.test", password, role=role)

        account("demo-admin", User.Role.ADMIN)
        librarian = account("demo-librarian01", User.Role.LIBRARIAN)
        account("demo-librarian02", User.Role.LIBRARIAN)
        readers = [account(f"demo-reader{number:02}", User.Role.READER) for number in range(1, 11)]

        groups = {
            "Công nghệ": ("Lập trình Python", "Cơ sở dữ liệu", "Mạng máy tính", "Kiểm thử phần mềm", "Thiết kế web"),
            "Văn học": ("Mùa gió", "Những trang thư", "Bên dòng sông", "Ngày trở về", "Góc phố nhỏ"),
            "Khoa học": ("Vật lý quanh ta", "Khám phá vũ trụ", "Thế giới sinh vật", "Hóa học đời sống", "Địa chất"),
            "Lịch sử": ("Lịch sử Đông Nam Á", "Di sản Việt Nam", "Đô thị xưa", "Văn minh thế giới", "Hành trình thương mại"),
            "Kỹ năng": ("Quản lý thời gian", "Tư duy phản biện", "Làm việc nhóm", "Kỹ năng thuyết trình", "Phương pháp học"),
        }
        authors = [Author.objects.get_or_create(name=name)[0] for name in
                   ("Nguyễn An", "Trần Minh", "Lê Lan", "Phạm Hòa", "Vũ Phương", "Đỗ Bình")]
        publisher, _ = Publisher.objects.get_or_create(name="Nhà xuất bản Ánh Dương")
        books = []
        for group, topics in groups.items():
            category, _ = Category.objects.get_or_create(name=group)
            for topic in topics:
                for volume in (1, 2):
                    number = len(books) + 1
                    isbn_base = f"978604000{number:03}"
                    checksum = -sum(int(digit) * (1 if i % 2 == 0 else 3) for i, digit in enumerate(isbn_base)) % 10
                    book = Book.objects.create(
                        code=f"DEMO{number:03}", isbn=f"{isbn_base}{checksum}", title=f"{topic} · Tập {volume}",
                        category=category, publisher=publisher, year=2020 + number % 5, shelf=f"K{number % 5 + 1}",
                        description=f"Tài liệu đọc và tham khảo về {topic.lower()}.",
                    )
                    book.authors.add(authors[number % len(authors)])
                    BookCopy.objects.bulk_create([
                        BookCopy(book=book, barcode=f"{book.code}-{copy}") for copy in range(1, 4)
                    ])
                    books.append(book)

        for index, reader in enumerate(readers):
            loan = request_loan(reader, books[index].pk)
            if index < 8:
                transition(librarian, loan.pk, "approve")
                transition(librarian, loan.pk, "handover")
                when = timezone.now() - timedelta(days=index * 18)
                Loan.objects.filter(pk=loan.pk).update(borrowed_at=when)
                if index in (2, 3, 4):
                    Loan.objects.filter(pk=loan.pk).update(due_on=timezone.localdate() - timedelta(days=index))
                if index in (0, 1, 4):
                    transition(librarian, loan.pk, "return")
            Notification.objects.create(reader=reader, message="Chào mừng bạn đến với thư viện trực tuyến.")
