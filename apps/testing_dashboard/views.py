from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from apps.library.views import require_admin

from .models import TestCase, TestResult, TestRun
from .runner import REPORTS, create_run, expire_runs, finish_run, run_tests


def worker_queue():
    if not settings.REDIS_URL:
        return None
    import django_rq
    from redis import Redis
    from redis.backoff import NoBackoff
    from redis.exceptions import RedisError
    from redis.retry import Retry
    from rq import Worker

    try:
        connection = Redis.from_url(
            settings.REDIS_URL, socket_connect_timeout=0.8, socket_timeout=1,
            retry=Retry(NoBackoff(), 0),
        )
        connection.ping()
        queue = django_rq.get_queue("testing", connection=connection)
        return queue if Worker.count(queue=queue) else None
    except (RedisError, ValueError):
        return None


@login_required
def index(request):
    require_admin(request.user)
    expire_runs()
    queue = worker_queue()
    if request.method == "POST":
        if queue is None:
            messages.error(request, "Worker kiểm thử chưa hoạt động. Có thể dùng lệnh run_library_tests.")
        else:
            try:
                run = create_run(request.POST.get("suite"))
            except ValueError as error:
                messages.error(request, str(error))
            else:
                try:
                    queue.enqueue(run_tests, run.pk, job_timeout=660, ttl=660)
                except Exception:
                    finish_run(run, TestRun.Status.ERROR, error="Không thể gửi tác vụ cho worker.")
                    messages.error(request, "Không thể gửi tác vụ cho worker.")
                else:
                    messages.success(request, "Đã đưa bộ kiểm thử vào hàng đợi.")
        return redirect("testing")
    counts = dict(TestResult.objects.values("outcome").annotate(total=Count("pk")).values_list("outcome", "total"))
    total = sum(counts.values())
    return render(request, "testing/testing.html", {
        "suites": settings.TEST_SUITES, "worker": queue is not None,
        "runs": TestRun.objects.select_related("suite").order_by("-pk")[:25],
        "active": TestRun.objects.filter(active_slot=1).exists(),
        "cases": TestCase.objects.count(), "total": total,
        "passed": round(100 * counts.get("passed", 0) / total, 1) if total else 0,
        "failed": round(100 * counts.get("failed", 0) / total, 1) if total else 0,
        "outcomes": {"labels": ["Passed", "Failed", "Skipped"], "values": [counts.get(k, 0) for k in ("passed", "failed", "skipped")]},
        "errors": TestResult.objects.filter(outcome="failed").select_related("case").order_by("-run_id", "-pk")[:10],
    })


@login_required
def report(request, pk):
    require_admin(request.user)
    run = get_object_or_404(TestRun, pk=pk)
    if run.report_file != f"run-{pk}.html":
        raise Http404
    try:
        response = FileResponse((REPORTS / run.report_file).open("rb"), content_type="text/html")
    except FileNotFoundError as error:
        raise Http404 from error
    response["Content-Security-Policy"] = "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:"
    return response


@login_required
def run_status(request):
    require_admin(request.user)
    expire_runs()
    return JsonResponse({"active": TestRun.objects.filter(active_slot=1).exists()})
