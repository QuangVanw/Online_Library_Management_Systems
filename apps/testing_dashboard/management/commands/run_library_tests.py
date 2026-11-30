from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ...models import TestRun
from ...runner import create_run, run_tests


class Command(BaseCommand):
    help = "Chạy và nhập kết quả bộ kiểm thử cố định vào dashboard."

    def add_arguments(self, parser):
        parser.add_argument("suite", choices=settings.TEST_SUITES)

    def handle(self, *args, **options):
        try:
            run = create_run(options["suite"])
        except ValueError as error:
            raise CommandError(str(error)) from error
        run_tests(run.pk)
        run.refresh_from_db()
        self.stdout.write(f"Lượt #{run.pk} · {run.get_state_display()} · {run.report_file}")
        if run.state != TestRun.Status.PASSED:
            raise CommandError(run.error or "Có bài kiểm thử thất bại.")
