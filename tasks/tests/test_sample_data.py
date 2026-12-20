from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase

from tasks.management.commands.load_sample_data import TASKS, WORKERS
from tasks.models import Position, Task


def load_sample_data() -> str:
    output = StringIO()
    call_command("load_sample_data", stdout=output)
    return output.getvalue()


class SampleDataTests(TestCase):
    def test_command_adds_workers_and_tasks(self) -> None:
        load_sample_data()
        task = Task.objects.get(name="Fix login redirect loop")

        self.assertEqual(get_user_model().objects.count(), len(WORKERS))
        self.assertEqual(Task.objects.count(), len(TASKS))
        self.assertTrue(task.is_overdue)
        self.assertEqual(task.assignees.count(), 2)
        self.assertEqual(task.tags.count(), 2)

    def test_second_run_does_not_add_duplicates(self) -> None:
        load_sample_data()

        self.assertIn("Added 0 workers and 0 tasks.", load_sample_data())
        self.assertEqual(Task.objects.count(), len(TASKS))

    def test_existing_records_are_not_changed(self) -> None:
        position = Position.objects.create(name="Developer")
        worker = get_user_model().objects.create_superuser(
            "anna.nowak", "own@example.com", "test-pass-12345"
        )
        load_sample_data()
        worker.refresh_from_db()

        self.assertEqual(Position.objects.get(name="Developer"), position)
        self.assertEqual(worker.email, "own@example.com")
        self.assertTrue(worker.is_superuser)
        self.assertTrue(worker.check_password("test-pass-12345"))

    def test_sample_workers_cannot_sign_in(self) -> None:
        load_sample_data()

        for worker in get_user_model().objects.all():
            with self.subTest(worker=worker.username):
                self.assertFalse(worker.has_usable_password())
                self.assertFalse(worker.is_staff or worker.is_superuser)
