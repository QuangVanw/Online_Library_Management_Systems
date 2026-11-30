import pytest
from django.core.management import call_command
from django.urls import reverse

from apps.library.models import Book, BookCopy, Loan, User
from apps.testing_dashboard import models as testing_models
from apps.testing_dashboard.runner import create_run, import_results


@pytest.mark.django_db
def test_disallows_unregistered_suite(settings):
    with pytest.raises(ValueError, match="không hợp lệ"):
        create_run("other")
    assert not testing_models.TestRun.objects.exists()


@pytest.mark.django_db
def test_reserves_only_one_run_slot():
    run = create_run("unit")
    with pytest.raises(ValueError, match="đang chờ"):
        create_run("api")
    assert testing_models.TestRun.objects.get() == run


@pytest.mark.django_db
def test_superseded_queue_does_not_expire_running_job():
    from datetime import timedelta
    from django.utils import timezone
    from apps.testing_dashboard.runner import expire_runs

    run = create_run("unit")
    testing_models.TestRun.objects.filter(pk=run.pk).update(
        created_at=timezone.now() - timedelta(minutes=15),
        started_at=timezone.now(), state=testing_models.TestRun.Status.RUNNING,
    )
    expire_runs()
    run.refresh_from_db()
    assert run.active_slot == 1


@pytest.mark.django_db
def test_import_renders_real_counts(client, admin_account, tmp_path):
    run = create_run("unit")
    xml = tmp_path / "junit.xml"
    xml.write_text(
        '<testsuite><testcase classname="unit" name="a" time="0.1" />'
        '<testcase classname="unit" name="b" time="0.2"><failure message="fixture failure" /></testcase>'
        '<testcase classname="unit" name="c" time="0"><skipped /></testcase></testsuite>',
        encoding="utf-8",
    )
    import_results(run, xml)
    import_results(run, xml)
    assert set(testing_models.TestResult.objects.values_list("outcome", flat=True)) == {"passed", "failed", "skipped"}
    assert testing_models.TestResult.objects.count() == 3
    client.force_login(admin_account)
    response = client.get(reverse("testing"))
    assert response.status_code == 200
    assert response.context["total"] == 3
    assert response.context["passed"] == response.context["failed"] == 33.3
    assert "fixture failure" in response.content.decode()


@pytest.mark.django_db
def test_reports_are_admin_only(client, reader, admin_account, monkeypatch, tmp_path):
    from apps.testing_dashboard import views

    run = create_run("unit")
    run.report_file = f"run-{run.pk}.html"
    run.save()
    (tmp_path / run.report_file).write_text("<title>pytest</title>", encoding="utf-8")
    monkeypatch.setattr(views, "REPORTS", tmp_path)
    url = reverse("test-report", args=[run.pk])
    client.force_login(reader)
    assert client.get(url).status_code == 403
    client.force_login(admin_account)
    response = client.get(url)
    try:
        assert response.status_code == 200
        assert b"pytest" in b"".join(response.streaming_content)
        assert "sandbox" in response["Content-Security-Policy"]
    finally:
        response.close()


@pytest.mark.django_db
def test_demo_seed_renders_statistics(client, settings, monkeypatch):
    settings.DEBUG = True
    monkeypatch.setenv("DEMO_PASSWORD", "Demo-Only-In-Test_2048")
    call_command("seed_demo")
    call_command("seed_demo")
    assert Book.objects.count() == 50
    assert BookCopy.objects.count() == 150
    assert User.objects.filter(role=User.Role.READER).count() == 10
    assert Loan.objects.count() == 10
    client.force_login(User.objects.get(username="demo-admin"))
    response = client.get(reverse("dashboard"))
    assert response.status_code == 200
    assert dict(response.context["stats"])["Đầu sách"] == 50
    assert dict(response.context["stats"])["Quá hạn"] == 2
    assert sum(response.context["monthly"]["values"]) == 8
