import datetime

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from tasks.models import Tag, Task, TaskType


class TaskViewsTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        cls.tomorrow = timezone.localdate() + datetime.timedelta(days=1)
        cls.worker = get_user_model().objects.create_user("anna")
        cls.task_type = TaskType.objects.create(name="Bug")
        cls.task = Task.objects.create(
            name="Fix login",
            task_type=cls.task_type,
            deadline=cls.tomorrow,
        )

    def setUp(self) -> None:
        self.client.force_login(self.worker)

    def test_home_page_counts_tasks_and_visits(self) -> None:
        Task.objects.create(
            name="Done",
            task_type=self.task_type,
            deadline=self.tomorrow,
            is_completed=True,
        )
        self.client.get(reverse("tasks:index"))
        context = self.client.get(reverse("tasks:index")).context

        self.assertEqual(context["num_tasks"], 2)
        self.assertEqual(context["num_pending_tasks"], 1)
        self.assertEqual(context["num_completed_tasks"], 1)
        self.assertEqual(context["num_workers"], 1)
        self.assertEqual(context["num_visits"], 2)

    def test_create_task_with_assignee_and_tag(self) -> None:
        tag = Tag.objects.create(name="backend")
        response = self.client.post(
            reverse("tasks:task-create"),
            {
                "name": "New task",
                "task_type": self.task_type.pk,
                "priority": Task.Priority.URGENT,
                "deadline": self.tomorrow,
                "assignees": [self.worker.pk],
                "tags": [tag.pk],
            },
        )
        task = Task.objects.get(name="New task")

        self.assertRedirects(response, task.get_absolute_url())
        self.assertEqual(list(task.assignees.all()), [self.worker])
        self.assertEqual(list(task.tags.all()), [tag])

    def test_delete_task(self) -> None:
        response = self.client.post(
            reverse("tasks:task-delete", args=[self.task.pk])
        )

        self.assertRedirects(response, reverse("tasks:task-list"))
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())

    def test_toggle_completion(self) -> None:
        url = reverse("tasks:task-toggle-completion", args=[self.task.pk])

        for expected in (True, False):
            self.client.post(url)
            self.task.refresh_from_db()
            self.assertEqual(self.task.is_completed, expected)

    def test_toggle_assignment(self) -> None:
        url = reverse("tasks:task-toggle-assignment", args=[self.task.pk])

        self.client.post(url)
        self.assertIn(self.worker, self.task.assignees.all())
        self.client.post(url)
        self.assertNotIn(self.worker, self.task.assignees.all())

    def test_toggles_do_not_accept_get_requests(self) -> None:
        for name in ("completion", "assignment"):
            with self.subTest(name=name):
                url = reverse(f"tasks:task-toggle-{name}", args=[self.task.pk])
                self.assertEqual(self.client.get(url).status_code, 405)

    def test_worker_page_splits_pending_and_completed_tasks(self) -> None:
        done = Task.objects.create(
            name="Done",
            task_type=self.task_type,
            deadline=self.tomorrow,
            is_completed=True,
        )
        Task.objects.create(
            name="Not mine",
            task_type=self.task_type,
            deadline=self.tomorrow,
        )
        self.worker.tasks.add(self.task, done)
        response = self.client.get(self.worker.get_absolute_url())

        self.assertEqual(list(response.context["pending_tasks"]), [self.task])
        self.assertEqual(list(response.context["completed_tasks"]), [done])
        self.assertNotContains(response, "Not mine")
