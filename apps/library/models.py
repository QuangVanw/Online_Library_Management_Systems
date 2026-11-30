from datetime import date
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator, MaxValueValidator, RegexValidator
from django.db import models
from django.utils import timezone


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Quản trị viên"
        LIBRARIAN = "librarian", "Thủ thư"
        READER = "reader", "Độc giả"

    role = models.CharField(max_length=12, choices=Role, default=Role.READER)

    @property
    def library_admin(self):
        return self.is_superuser or self.role == self.Role.ADMIN

    @property
    def library_staff(self):
        return self.library_admin or self.role == self.Role.LIBRARIAN


class NamedModel(models.Model):
    name = models.CharField("Tên", max_length=180, unique=True)

    class Meta:
        abstract = True
        ordering = ("name",)

    def __str__(self):
        return self.name


class Category(NamedModel):
    pass


class Author(NamedModel):
    pass


class Publisher(NamedModel):
    pass


def current_year():
    return date.today().year


class Book(models.Model):
    code = models.CharField("Mã sách", max_length=32, unique=True)
    isbn = models.CharField("ISBN", max_length=13, unique=True, validators=[
        RegexValidator(r"^(?:[0-9]{9}[0-9X]|[0-9]{13})$", "ISBN phải có 10 hoặc 13 ký tự hợp lệ."),
    ])
    title = models.CharField("Tên sách", max_length=240, db_index=True)
    authors = models.ManyToManyField(Author, verbose_name="Tác giả")
    category = models.ForeignKey(Category, models.PROTECT, verbose_name="Thể loại")
    publisher = models.ForeignKey(Publisher, models.PROTECT, verbose_name="Nhà xuất bản")
    year = models.PositiveSmallIntegerField("Năm xuất bản", validators=[MinValueValidator(1), MaxValueValidator(current_year)])
    description = models.TextField("Mô tả", blank=True)
    cover = models.ImageField("Ảnh bìa", upload_to="covers/", blank=True)
    shelf = models.CharField("Vị trí kệ", max_length=60)
    archived = models.BooleanField("Đã lưu trữ", default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class BookCopy(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "available", "Khả dụng"
        RESERVED = "reserved", "Đã giữ"
        BORROWED = "borrowed", "Đang mượn"
        RETIRED = "retired", "Ngừng sử dụng"

    book = models.ForeignKey(Book, models.PROTECT, related_name="copies", verbose_name="Đầu sách")
    barcode = models.CharField("Mã bản sao", max_length=48, unique=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.AVAILABLE, db_index=True)

    def __str__(self):
        return self.barcode


class LibrarySettings(models.Model):
    max_books = models.PositiveSmallIntegerField("Số sách tối đa", default=3, validators=[MinValueValidator(1)])
    loan_days = models.PositiveSmallIntegerField("Số ngày mượn", default=14, validators=[MinValueValidator(1)])
    renewal_days = models.PositiveSmallIntegerField("Số ngày gia hạn", default=7, validators=[MinValueValidator(1)])
    max_renewals = models.PositiveSmallIntegerField("Số lần gia hạn tối đa", default=1)
    daily_fine = models.PositiveIntegerField("Phạt mỗi ngày (đồng)", default=2000)

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(pk=1)[0]


class Loan(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Chờ duyệt"
        APPROVED = "approved", "Đã duyệt"
        BORROWED = "borrowed", "Đang mượn"
        RETURNED = "returned", "Đã trả"
        REJECTED = "rejected", "Từ chối"
        CANCELLED = "cancelled", "Đã hủy"

    reader = models.ForeignKey(User, models.PROTECT, related_name="loans")
    book = models.ForeignKey(Book, models.PROTECT)
    copy = models.ForeignKey(BookCopy, models.PROTECT, null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status, default=Status.PENDING, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    borrowed_at = models.DateTimeField(null=True, blank=True, db_index=True)
    due_on = models.DateField(null=True, blank=True, db_index=True)
    returned_on = models.DateField(null=True, blank=True)
    renewals = models.PositiveSmallIntegerField(default=0)

    @property
    def overdue(self):
        return bool(self.due_on and (self.returned_on or timezone.localdate()) > self.due_on)


class Fine(models.Model):
    loan = models.OneToOneField(Loan, models.PROTECT, related_name="fine")
    amount = models.PositiveIntegerField()
    paid = models.BooleanField(default=False)


class Notification(models.Model):
    reader = models.ForeignKey(User, models.CASCADE)
    message = models.CharField(max_length=250)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ActivityLog(models.Model):
    actor = models.ForeignKey(User, models.SET_NULL, null=True)
    action = models.CharField(max_length=120)
    reference = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
