# Hệ thống quản lý thư viện trực tuyến

Ứng dụng Django tiếng Việt cho ba vai trò quản trị viên, thủ thư và độc giả. Dữ liệu nghiệp vụ lưu trên MySQL/MariaDB. Bộ kiểm thử dùng Pytest, DRF APIClient và Selenium WebDriver.

## Chạy trên Windows với VS Code và XAMPP

1. Trong XAMPP Control Panel, bật **MySQL**. Bật **Apache** để mở phpMyAdmin tại [localhost/phpmyadmin](http://localhost/phpmyadmin/). Django sử dụng máy chủ Python riêng.
2. Trong phpMyAdmin, chọn **Cơ sở dữ liệu**, tạo `library_management` với collation `utf8mb4_unicode_ci`. Django migrations sẽ tạo bảng.
3. Mở thư mục dự án trong VS Code, cài extension **Python** và **Python Debugger** của Microsoft. Chọn interpreter `.venv\Scripts\python.exe`.

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Đặt khóa vừa sinh vào `DJANGO_SECRET_KEY` trong `.env`. Điền `DB_PASSWORD` theo tài khoản MariaDB. Mặc định kết nối `127.0.0.1:3306` bằng tài khoản `root` trong phát triển cục bộ. Nếu `.env` đã được cấu hình, giữ tệp hiện có.

```powershell
.\.venv\Scripts\python.exe manage.py check --database default
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

Mở [trang thư viện](http://127.0.0.1:8000/) hoặc chọn cấu hình **Django · Thư viện** trong Run and Debug. Tài khoản tạo bằng `createsuperuser` truy cập được dashboard và [Django Admin](http://127.0.0.1:8000/admin/). Quản trị viên có thể phân vai trò trong mục **Tài khoản**. Người đăng ký tự nhận vai trò độc giả.

| Lỗi | Kiểm tra |
| --- | --- |
| Không kết nối được MariaDB | Kiểm tra nút MySQL trong XAMPP, `DB_HOST`, `DB_PORT` và cổng trong XAMPP Config. |
| Access denied | Kiểm tra `DB_USER`, `DB_PASSWORD` và quyền trên schema. |
| No module named MySQLdb / pymysql | Cài lại `requirements.txt` bằng interpreter của `.venv`. Dự án cấu hình PyMySQL cho backend MySQL của Django. |
| Migration thất bại | Chạy `manage.py showmigrations` và `manage.py check --database default`. Kiểm tra schema, phiên bản máy chủ và quyền tạo bảng. |
| Không nhận email khôi phục | Khi phát triển, xem liên kết trong console Django. Cấu hình SMTP theo các biến trong `.env.example` để gửi email. |

## Dữ liệu demo

```powershell
.\.venv\Scripts\python.exe manage.py seed_demo
```

Điền mật khẩu mạnh khi được hỏi, hoặc cấp `DEMO_PASSWORD` trong môi trường của lệnh. Mọi tài khoản demo dùng mật khẩu vừa cung cấp. Lệnh chỉ hoạt động với `DJANGO_DEBUG=1` và tạo 50 đầu sách, 150 bản sao, phiếu mượn ở nhiều trạng thái và thông báo.

| Vai trò | Tên đăng nhập |
| --- | --- |
| Quản trị viên | `demo-admin` |
| Thủ thư | `demo-librarian01`, `demo-librarian02` |
| Độc giả | `demo-reader01` đến `demo-reader10` |

## Nghiệp vụ

- Quản trị viên quản lý tài khoản, tác giả, thể loại, nhà xuất bản, quy định, thống kê và kiểm thử. Thủ thư quản lý sách, bản sao, độc giả, mượn trả và phí phạt.
- Gửi yêu cầu giữ nguyên tồn kho. Khi duyệt, hệ thống dùng transaction và khóa bản ghi để giữ một bản sao. Hạn trả bắt đầu khi bàn giao. Hủy phiếu đã duyệt hoặc xác nhận trả sẽ giải phóng bản sao.
- Phí phạt là số ngày trả trễ nhân với mức phí theo ngày. Nhãn quá hạn được suy ra từ ngày trả và hạn trả. Độc giả có thể gia hạn khi phiếu còn hạn, chưa hết lượt và đầu sách không có người khác chờ.
- API dùng phiên Django. Với client có kiểm tra CSRF, lấy cookie CSRF từ biểu mẫu đăng nhập rồi gửi cùng header `X-CSRFToken` khi POST, PATCH hoặc PUT.

## Pytest, Selenium và báo cáo

```powershell
.\.venv\Scripts\python.exe -m pytest -m "not e2e" --html=reports/pytest.html --self-contained-html --junitxml=reports/pytest.xml

$env:LIBRARY_RUN_E2E = "1"
.\.venv\Scripts\python.exe -m pytest -m e2e --html=reports/selenium.html --self-contained-html
```

Cài Chrome trước khi chạy Selenium. Selenium Manager tự tìm driver. Nếu Windows chặn Selenium Manager, có thể cung cấp đường dẫn tới ChromeDriver được hệ thống cho phép và khớp phiên bản Chrome. [Hướng dẫn chọn phiên bản ChromeDriver](https://developer.chrome.com/docs/chromedriver/downloads/version-selection).

```powershell
$env:CHROMEDRIVER = "C:\Tools\chromedriver.exe"
$env:LIBRARY_RUN_E2E = "1"
.\.venv\Scripts\python.exe -m pytest --html=reports/pytest.html --self-contained-html --junitxml=reports/pytest.xml
```

Mở tệp HTML trong thư mục `reports`. Báo cáo ghi thời điểm, tổng số ca, trạng thái, thời gian và lỗi, kèm ảnh chụp nếu Selenium đã mở được trình duyệt lúc xảy ra lỗi.

Pytest mặc định dùng SQLite tạm thời. Kiểm thử khóa bản ghi cần MySQL/MariaDB. Để chạy trên MySQL/MariaDB, tạo schema `library_ci` riêng và cấp cho tài khoản kiểm thử quyền tạo, xóa và truy cập schema `library_ci_test`. Đặt `LIBRARY_TEST_MYSQL=1` và các biến `CI_DB_HOST`, `CI_DB_PORT`, `CI_DB_USER`, `CI_DB_PASSWORD` trước khi chạy. Pytest sử dụng `library_ci_test`. Cấu hình kiểm thử không đọc `.env` nghiệp vụ. GitHub Actions khởi tạo MySQL riêng, chạy Chrome headless và tải báo cáo thành artifact.

## Dashboard kiểm thử

Đăng nhập quản trị viên và mở [dashboard kiểm thử](http://127.0.0.1:8000/admin-dashboard/testing/). Với Redis chưa bật, có thể chạy bộ cố định từ CLI để tạo báo cáo HTML và ghi kết quả thật vào dashboard.

```powershell
.\.venv\Scripts\python.exe manage.py run_library_tests unit
.\.venv\Scripts\python.exe manage.py run_library_tests api
.\.venv\Scripts\python.exe manage.py run_library_tests all
```

Có bốn bộ `unit`, `api`, `e2e`, `all`. Bộ `e2e` và `all` cần ChromeDriver. Lượt chạy dùng tiến trình riêng, DB SQLite kiểm thử và giới hạn 10 phút. Chỉ một lượt được giữ chỗ tại một thời điểm. Báo cáo phải nằm trên ổ đĩa mà web và worker cùng truy cập.

Để bật chạy từ dashboard, cấu hình `REDIS_URL` cho cả web và worker. Chạy worker RQ trên Linux hoặc WSL bằng tài khoản hệ điều hành riêng, không có quyền quản trị. Cấp quyền đọc mã nguồn, ghi `reports/` và quyền SELECT, INSERT, UPDATE trên bốn bảng `testing_dashboard_testsuite`, `testing_dashboard_testcase`, `testing_dashboard_testrun`, `testing_dashboard_testresult`. Cấp `WORKER_DB_USER`, `WORKER_DB_PASSWORD`, `DJANGO_SECRET_KEY` riêng cho tiến trình worker. Đặt `DB_HOST`, `DB_PORT`, `DB_NAME` trỏ đến schema lưu kết quả và cài Chrome/ChromeDriver nếu chạy E2E. Cần cài dependencies vào môi trường Python của chính Linux hoặc WSL.

```bash
python manage.py rqworker testing --settings=config.worker_settings --serializer rq.serializers.JSONSerializer
```

## Cấu trúc mã nguồn

```text
config/                  Cấu hình Django, URL, WSGI, ASGI và môi trường test
apps/
  accounts/              Đăng ký, hồ sơ, quản lý tài khoản, nhật ký
  books/                 Danh mục, ảnh bìa, đầu sách và bản sao
  borrowing/             Nghiệp vụ phiếu mượn, trả và phí phạt
  dashboard/             Thống kê thư viện
  library/               Models dùng chung, migrations, API và dữ liệu demo
  notifications/         Hộp thông báo của độc giả
  testing_dashboard/     Worker, lượt chạy, kết quả và báo cáo
templates/               Giao diện tiếng Việt theo module
static/                  CSS và JavaScript
media/                   Ảnh bìa được tải lên
tests/{unit,api,e2e}/     Ca kiểm thử và fixtures trong conftest.py
scripts/test.ps1         Chạy test trên Windows
reports/                 Báo cáo HTML và JUnit XML
.github/workflows/       CI với MySQL và Chrome
.vscode/                 Cấu hình chạy, debug và khám phá Pytest
```

Model `Loan` lưu yêu cầu và lịch sử mượn trên cùng một bản ghi. Mỗi chuyển trạng thái cập nhật phiếu này để giữ cùng một định danh xuyên suốt quy trình. Django ORM quản lý bảng liên kết sách–tác giả và các migrations.

Ở môi trường triển khai, đặt `DJANGO_DEBUG=0`, dùng khóa bí mật riêng, cấu hình `DJANGO_ALLOWED_HOSTS`, thiết lập HTTPS/SMTP, phục vụ tệp tĩnh và media qua máy chủ phù hợp. Các tài khoản DB ứng dụng, worker và CI có quyền riêng.
