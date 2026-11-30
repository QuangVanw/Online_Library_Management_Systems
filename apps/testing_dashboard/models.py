from django.db import models


class TestSuite(models.Model):
    key = models.CharField(max_length=16, unique=True)


class TestCase(models.Model):
    node_id = models.CharField(max_length=255, unique=True)


class TestRun(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "Đang chờ"
        RUNNING = "running", "Đang chạy"
        PASSED = "passed", "Thành công"
        FAILED = "failed", "Thất bại"
        ERROR = "error", "Lỗi thực thi"

    suite = models.ForeignKey(TestSuite, models.PROTECT)
    state = models.CharField(max_length=12, choices=Status, default=Status.QUEUED)
    active_slot = models.PositiveSmallIntegerField(null=True, unique=True, default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    duration = models.FloatField(default=0)
    report_file = models.CharField(max_length=80, blank=True)
    error = models.CharField(max_length=250, blank=True)


class TestResult(models.Model):
    run = models.ForeignKey(TestRun, models.CASCADE, related_name="results")
    case = models.ForeignKey(TestCase, models.PROTECT)
    outcome = models.CharField(max_length=12)
    duration = models.FloatField(default=0)
    detail = models.TextField(blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("run", "case"), name="unique_test_result")]
