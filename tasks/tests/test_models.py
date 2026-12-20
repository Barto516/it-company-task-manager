import datetime

from django.contrib.auth import get_user_model
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from tasks.models import Position, Tag, Task, TaskType


class ModelTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.today = timezone.localdate()
        cls.position = Position.objects.create(name="Developer")
        cls.task_type = TaskType.objects.create(name="Bug")
        cls.worker = get_user_model().objects.create_user(
            username="anna.nowak",
            password="test-pass-12345",
            first_name="Anna",
            last_name="Nowak",
            position=cls.position,
        )
        cls.task = Task.objects.create(
            name="Fix login",
            task_type=cls.task_type,
            deadline=cls.today,
        )

    def test_simple_models_str(self) -> None:
        tag = Tag.objects.create(name="backend")

        self.assertEqual(str(self.position), "Developer")
        self.assertEqual(str(self.task_type), "Bug")
        self.assertEqual(str(tag), "backend")
        self.assertEqual(str(self.task), "Fix login")

    def test_worker_str_with_full_name(self) -> None:
        self.assertEqual(str(self.worker), "Anna Nowak (anna.nowak)")

    def test_worker_str_without_full_name(self) -> None:
        worker = get_user_model()(username="no.name")

        self.assertEqual(str(worker), "no.name")

    def test_task_is_overdue_only_after_deadline(self) -> None:
        self.assertFalse(self.task.is_overdue)

        self.task.deadline = self.today - datetime.timedelta(days=1)
        self.assertTrue(self.task.is_overdue)

    def test_completed_task_is_never_overdue(self) -> None:
        self.task.deadline = self.today - datetime.timedelta(days=1)
        self.task.is_completed = True

        self.assertFalse(self.task.is_overdue)

    def test_every_priority_has_its_own_badge(self) -> None:
        badges = {
            Task(priority=priority).priority_badge
            for priority in Task.Priority.values
        }

        self.assertEqual(badges, {"danger", "warning", "primary", "secondary"})

    def test_pending_tasks_are_listed_before_completed(self) -> None:
        Task.objects.create(
            name="Old but done",
            task_type=self.task_type,
            deadline=self.today - datetime.timedelta(days=10),
            is_completed=True,
        )
        names = list(Task.objects.values_list("name", flat=True))

        self.assertEqual(names, ["Fix login", "Old but done"])

    def test_deleting_position_keeps_the_worker(self) -> None:
        self.position.delete()
        self.worker.refresh_from_db()

        self.assertIsNone(self.worker.position)

    def test_task_type_in_use_cannot_be_deleted(self) -> None:
        with self.assertRaises(ProtectedError):
            self.task_type.delete()
