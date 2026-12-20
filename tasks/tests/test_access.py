from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from tasks.models import Position, Tag, Task, TaskType

PASSWORD = "test-pass-12345"


class LoginRequiredTests(TestCase):
    def test_all_pages_redirect_anonymous_user_to_login(self) -> None:
        urls = [reverse("tasks:index")]
        for name in ("task", "worker", "position", "task-type", "tag"):
            urls += [
                reverse(f"tasks:{name}-list"),
                reverse(f"tasks:{name}-create"),
                reverse(f"tasks:{name}-update", args=[1]),
                reverse(f"tasks:{name}-delete", args=[1]),
            ]
        urls += [
            reverse("tasks:task-detail", args=[1]),
            reverse("tasks:worker-detail", args=[1]),
            reverse("tasks:task-toggle-completion", args=[1]),
            reverse("tasks:task-toggle-assignment", args=[1]),
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertRedirects(
                    self.client.get(url),
                    f"{reverse('login')}?next={url}",
                )


class LoginTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        get_user_model().objects.create_user("anna", password=PASSWORD)

    def log_in(self, **kwargs) -> None:
        self.client.post(
            reverse("login"),
            {"username": "anna", "password": PASSWORD, **kwargs},
        )

    def test_remember_me_keeps_the_session(self) -> None:
        self.log_in(remember_me="on")

        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_session_ends_with_browser_without_remember_me(self) -> None:
        self.log_in()

        self.assertIn("_auth_user_id", self.client.session)
        self.assertTrue(self.client.session.get_expire_at_browser_close())


class WorkerPermissionsTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        user_model = get_user_model()
        cls.anna = user_model.objects.create_user("anna", password=PASSWORD)
        cls.admin = user_model.objects.create_superuser(
            "admin",
            email="admin@example.com",
            password=PASSWORD,
        )

    def update_email(self, worker, email: str):
        return self.client.post(
            reverse("tasks:worker-update", args=[worker.pk]),
            {"email": email},
        )

    def test_worker_cannot_edit_another_account(self) -> None:
        self.client.force_login(self.anna)
        response = self.update_email(self.admin, "evil@example.com")
        self.admin.refresh_from_db()

        self.assertEqual(response.status_code, 403)
        self.assertEqual(self.admin.email, "admin@example.com")

    def test_worker_cannot_delete_another_account(self) -> None:
        self.client.force_login(self.anna)
        response = self.client.post(
            reverse("tasks:worker-delete", args=[self.admin.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            get_user_model().objects.filter(pk=self.admin.pk).exists()
        )

    def test_worker_can_edit_own_account(self) -> None:
        self.client.force_login(self.anna)
        response = self.update_email(self.anna, "anna@example.com")
        self.anna.refresh_from_db()

        self.assertRedirects(response, self.anna.get_absolute_url())
        self.assertEqual(self.anna.email, "anna@example.com")

    def test_superuser_can_delete_any_account(self) -> None:
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("tasks:worker-delete", args=[self.anna.pk])
        )

        self.assertRedirects(response, reverse("tasks:worker-list"))
        self.assertFalse(
            get_user_model().objects.filter(pk=self.anna.pk).exists()
        )


class NamedModelTests(TestCase):
    def setUp(self) -> None:
        worker = get_user_model().objects.create_user("anna")
        self.client.force_login(worker)

    def test_create_update_and_delete(self) -> None:
        models = (
            (Position, "position"),
            (TaskType, "task-type"),
            (Tag, "tag"),
        )
        for model, name in models:
            with self.subTest(model=name):
                list_url = reverse(f"tasks:{name}-list")

                response = self.client.post(
                    reverse(f"tasks:{name}-create"), {"name": "First"}
                )
                self.assertRedirects(response, list_url)
                instance = model.objects.get(name="First")

                self.client.post(
                    reverse(f"tasks:{name}-update", args=[instance.pk]),
                    {"name": "Second"},
                )
                self.assertContains(self.client.get(list_url), "Second")

                self.client.post(
                    reverse(f"tasks:{name}-delete", args=[instance.pk])
                )
                self.assertFalse(model.objects.exists())

    def test_deleting_task_type_in_use_shows_message(self) -> None:
        task_type = TaskType.objects.create(name="Bug")
        Task.objects.create(
            name="Fix login", task_type=task_type, deadline="2030-01-01"
        )
        response = self.client.post(
            reverse("tasks:task-type-delete", args=[task_type.pk]),
            follow=True,
        )

        self.assertContains(response, "cannot be deleted")
        self.assertTrue(TaskType.objects.filter(pk=task_type.pk).exists())
