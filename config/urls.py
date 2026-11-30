from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth
from django.urls import include, path, reverse_lazy
from rest_framework.routers import DefaultRouter

from apps.accounts import views as accounts
from apps.books import views as books
from apps.borrowing import views as borrowing
from apps.dashboard import views as dashboard
from apps.library import api
from apps.notifications import views as notifications
from apps.testing_dashboard import views as testing

router = DefaultRouter()
router.register("books", api.BookAPI, basename="api-books")
router.register("loans", api.LoanAPI, basename="api-loans")

urlpatterns = [
    path("", dashboard.dashboard, name="dashboard"),
    path("admin/", admin.site.urls),
    path("admin-dashboard/testing/", testing.index, name="testing"),
    path("admin-dashboard/testing/report/<int:pk>/", testing.report, name="test-report"),
    path("admin-dashboard/testing/status/", testing.run_status, name="test-status"),
    path("dang-ky/", accounts.register, name="register"),
    path("dang-nhap/", auth.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("dang-xuat/", auth.LogoutView.as_view(), name="logout"),
    path("doi-mat-khau/", auth.PasswordChangeView.as_view(template_name="form.html", extra_context={"title": "Đổi mật khẩu"}, success_url=reverse_lazy("profile")), name="password_change"),
    path("mat-khau/quen/", auth.PasswordResetView.as_view(template_name="form.html", extra_context={"title": "Khôi phục mật khẩu"}), name="password_reset"),
    path("mat-khau/da-gui/", auth.PasswordResetDoneView.as_view(), name="password_reset_done"),
    path("mat-khau/<uidb64>/<token>/", auth.PasswordResetConfirmView.as_view(), name="password_reset_confirm"),
    path("mat-khau/hoan-tat/", auth.PasswordResetCompleteView.as_view(), name="password_reset_complete"),
    path("ho-so/", accounts.profile, name="profile"),
    path("sach/", books.books, name="books"),
    path("sach/them/", books.book_edit, name="book-add"),
    path("sach/<int:pk>/", books.book_detail, name="book"),
    path("sach/<int:pk>/sua/", books.book_edit, name="book-edit"),
    path("sach/<int:pk>/luu-tru/", books.archive, name="book-archive"),
    path("sach/<int:pk>/muon/", borrowing.loan_request, name="loan-request"),
    path("ban-sao/", books.copies, name="copies"),
    path("ban-sao/them/", books.copy_edit, name="copy-add"),
    path("ban-sao/<int:pk>/sua/", books.copy_edit, name="copy-edit"),
    path("ban-sao/<int:pk>/trang-thai/", books.toggle_copy, name="copy-toggle"),
    path("muon-tra/", borrowing.loans, name="loans"),
    path("muon-tra/<int:pk>/phi/", borrowing.pay_fine, name="pay-fine"),
    path("muon-tra/<int:pk>/<str:action>/", borrowing.loan_action, name="loan-action"),
    path("thong-bao/", notifications.notifications, name="notifications"),
    path("tai-khoan/", accounts.users, name="users"),
    path("tai-khoan/<int:pk>/", accounts.user_edit, name="user-edit"),
    path("lich-su/", accounts.activity, name="activity"),
    path("danh-muc/<str:kind>/", books.resources, name="resources"),
    path("danh-muc/<str:kind>/<int:pk>/", books.resources, name="resource-edit"),
    path("danh-muc/<str:kind>/<int:pk>/xoa/", books.resource_delete, name="resource-delete"),
    path("quy-dinh/", borrowing.policy, name="policy"),
    path("api/login/", api.api_login, name="api-login"),
    path("api/", include(router.urls)),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
