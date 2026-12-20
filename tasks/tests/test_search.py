from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from tasks.models import Position, Tag, Task, TaskType

TASK_LIST_URL = reverse("tasks:task-list")


class SearchTests(TestCase):
    @classmethod
    def setUpTestData(cls) -> None:
        user_model = get_user_model()
        cls.worker = user_model.objects.create_user("anna.nowak")
        user_model.objects.create_user("jan.kowal")
        for model in (Position, Tag, TaskType):
            model.objects.create(name="Alpha")
            model.objects.create(name="Beta")
        task_type = TaskType.objects.get(name="Alpha")
        for number in range(12):
            Task.objects.create(
                name=f"Fix bug {number:02}",
                task_type=task_type,
                deadline="2030-01-01",
            )
        Task.objects.create(
            name="Write docs", task_type=task_type, deadline="2030-01-01"
        )

    def setUp(self) -> None:
        self.client.force_login(self.worker)

    def test_search_is_case_insensitive_on_every_list(self) -> None:
        searches = (
            ("task-list", "DOCS", "name", "Write docs"),
            ("worker-list", "JAN", "username", "jan.kowal"),
            ("position-list", "alp", "name", "Alpha"),
            ("task-type-list", "BET", "name", "Beta"),
            ("tag-list", "beta", "name", "Beta"),
        )
        for url_name, query, field, expected in searches:
            with self.subTest(url_name=url_name):
                response = self.client.get(
                    reverse(f"tasks:{url_name}"), {"query": query}
                )
                found = [
                    getattr(result, field)
                    for result in response.context["object_list"]
                ]
                self.assertEqual(found, [expected])

    def test_search_without_results_shows_message(self) -> None:
        response = self.client.get(TASK_LIST_URL, {"query": "nothing"})

        self.assertContains(response, "No tasks match")

    def test_pagination_keeps_search_text(self) -> None:
        response = self.client.get(TASK_LIST_URL, {"query": "bug"})
        self.assertEqual(len(response.context["task_list"]), 10)
        self.assertContains(response, 'href="?query=bug&amp;page=2"')

        response = self.client.get(
            TASK_LIST_URL, {"query": "bug", "page": 2}
        )
        self.assertEqual(len(response.context["task_list"]), 2)
        self.assertContains(response, 'value="bug"')

    def test_search_text_is_escaped(self) -> None:
        response = self.client.get(
            TASK_LIST_URL, {"query": "<script>alert(1)</script>"}
        )

        self.assertNotContains(response, "<script>alert(1)")
