import datetime

from django.test import TestCase
from django.utils import timezone

from tasks.forms import TaskForm, WorkerCreationForm, WorkerUpdateForm
from tasks.models import Position, Task, TaskType


class TaskFormTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.today = timezone.localdate()
        cls.yesterday = cls.today - datetime.timedelta(days=1)
        cls.task_type = TaskType.objects.create(name="Bug")
        cls.old_task = Task.objects.create(
            name="Old task",
            task_type=cls.task_type,
            deadline=cls.yesterday,
        )

    def get_data(self, **kwargs) -> dict:
        data = {
            "name": "Fix login",
            "task_type": self.task_type.pk,
            "priority": Task.Priority.HIGH,
            "deadline": self.today,
        }
        return {**data, **kwargs}

    def test_deadline_today_is_valid(self) -> None:
        self.assertTrue(TaskForm(data=self.get_data()).is_valid())

    def test_new_task_with_past_deadline_is_not_valid(self) -> None:
        form = TaskForm(data=self.get_data(deadline=self.yesterday))

        self.assertFalse(form.is_valid())
        self.assertIn("deadline", form.errors)

    def test_old_task_can_be_edited_with_unchanged_deadline(self) -> None:
        form = TaskForm(
            data=self.get_data(deadline=self.yesterday),
            instance=self.old_task,
        )

        self.assertTrue(form.is_valid())

    def test_old_task_deadline_cannot_be_moved_to_another_past_day(
        self,
    ) -> None:
        past = self.yesterday - datetime.timedelta(days=1)
        form = TaskForm(
            data=self.get_data(deadline=past),
            instance=self.old_task,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("deadline", form.errors)


class WorkerFormTests(TestCase):
    def test_worker_is_created_with_position_and_hashed_password(
        self,
    ) -> None:
        position = Position.objects.create(name="QA")
        form = WorkerCreationForm(
            data={
                "username": "new.worker",
                "password1": "test-pass-12345",
                "password2": "test-pass-12345",
                "first_name": "New",
                "last_name": "Worker",
                "email": "new@example.com",
                "position": position.pk,
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        worker = form.save()
        self.assertEqual(worker.position, position)
        self.assertTrue(worker.check_password("test-pass-12345"))

    def test_forms_do_not_expose_permission_fields(self) -> None:
        forbidden = {"is_staff", "is_superuser", "groups", "user_permissions"}

        for form_class in (WorkerCreationForm, WorkerUpdateForm):
            with self.subTest(form=form_class.__name__):
                self.assertFalse(forbidden & set(form_class().fields))
