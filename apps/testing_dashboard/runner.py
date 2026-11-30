import hashlib
import os
import subprocess
import sys
import time
from xml.etree import ElementTree

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from .models import TestCase, TestResult, TestRun, TestSuite

TIMEOUT = 600
REPORTS = settings.BASE_DIR / "reports"


def expire_runs():
    cutoff = timezone.now() - timezone.timedelta(seconds=TIMEOUT + 120)
    TestRun.objects.filter(active_slot=1).filter(
        Q(state=TestRun.Status.QUEUED, created_at__lt=cutoff)
        | Q(state=TestRun.Status.RUNNING, started_at__lt=cutoff),
    ).update(
        state=TestRun.Status.ERROR, active_slot=None, finished_at=timezone.now(),
        error="Công việc quá thời hạn hoặc worker đã ngừng.",
    )


def create_run(key):
    if key not in settings.TEST_SUITES:
        raise ValueError("Bộ kiểm thử không hợp lệ.")
    expire_runs()
    suite, _ = TestSuite.objects.get_or_create(key=key)
    try:
        with transaction.atomic():
            return TestRun.objects.create(suite=suite)
    except IntegrityError as error:
        raise ValueError("Đã có một lượt kiểm thử đang chờ hoặc đang chạy.") from error


def finish_run(run, state, duration=0, error="", report=""):
    TestRun.objects.filter(pk=run.pk, active_slot=1).update(
        state=state, duration=duration, error=error, report_file=report,
        active_slot=None, finished_at=timezone.now(),
    )


def import_results(run, xml_file):
    cases = {}
    for row in ElementTree.parse(xml_file).getroot().iter("testcase"):
        node = row.attrib.get("classname", "") + "::" + row.attrib["name"]
        if len(node) > 255:
            digest = hashlib.sha256(node.encode()).hexdigest()[:16]
            node = node[:238] + "-" + digest
        outcome, detail = "passed", ""
        for tag, result in (("error", "failed"), ("failure", "failed"), ("skipped", "skipped")):
            item = row.find(tag)
            if item is not None:
                outcome = result
                detail = item.get("message", "")[:1000]
                break
        old = cases.get(node)
        if old and old[0] == "failed":
            continue
        cases[node] = (outcome, float(row.attrib.get("time", 0)), detail)
    with transaction.atomic():
        for node, (outcome, duration, detail) in cases.items():
            case, _ = TestCase.objects.get_or_create(node_id=node)
            TestResult.objects.update_or_create(
                run=run, case=case, defaults={"outcome": outcome, "duration": duration, "detail": detail},
            )


def run_tests(run_id):
    claimed = TestRun.objects.filter(pk=run_id, state=TestRun.Status.QUEUED, active_slot=1).update(
        state=TestRun.Status.RUNNING, started_at=timezone.now(),
    )
    if not claimed:
        return
    run = TestRun.objects.select_related("suite").get(pk=run_id)
    start = time.monotonic()
    try:
        REPORTS.mkdir(exist_ok=True)
        html = REPORTS / f"run-{run.pk}.html"
        xml = REPORTS / f"run-{run.pk}.xml"
        allowed = {"path", "systemroot", "windir", "temp", "tmp", "userprofile", "home", "localappdata", "programfiles", "programfiles(x86)", "chromedriver", "chrome_binary"}
        env = {key: value for key, value in os.environ.items() if key.lower() in allowed}
        env.update(DJANGO_SETTINGS_MODULE="config.test_settings", LIBRARY_TEST_MYSQL="0", LIBRARY_RUN_E2E="1", DJANGO_SKIP_DOTENV="1")
        args = [
            sys.executable, "-m", "pytest", *settings.TEST_SUITES[run.suite.key],
            "--tb=short", f"--html={html}", "--self-contained-html", f"--junitxml={xml}",
        ]
        result = subprocess.run(args, cwd=settings.BASE_DIR, env=env, timeout=TIMEOUT,
                                check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if xml.exists():
            import_results(run, xml)
        states = {0: TestRun.Status.PASSED, 1: TestRun.Status.FAILED}
        finish_run(run, states.get(result.returncode, TestRun.Status.ERROR), time.monotonic() - start,
                   error="" if result.returncode in states else f"pytest thoát với mã {result.returncode}.",
                   report=html.name if html.is_file() else "")
    except subprocess.TimeoutExpired:
        finish_run(run, TestRun.Status.ERROR, time.monotonic() - start, "Bộ kiểm thử vượt quá 10 phút.")
    except Exception:
        finish_run(run, TestRun.Status.ERROR, time.monotonic() - start, "Không thể thực thi hoặc nhập kết quả pytest.")
        raise
