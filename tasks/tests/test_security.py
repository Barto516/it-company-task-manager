import logging

from axes.models import AccessAttempt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from tasks.models import Tag

LOGIN_URL = reverse("login")
PASSWORD = "test-pass-12345"


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class LoginLimitTests(TestCase):
    """Use a fast hasher, because these tests sign in many times."""

    @classmethod
    def setUpTestData(cls) -> None:
        for username in ("anna", "jan"):
            get_user_model().objects.create_user(username, password=PASSWORD)

    def setUp(self) -> None:
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def log_in(self, username: str = "anna", password: str = PASSWORD):
        return self.client.post(
            LOGIN_URL, {"username": username, "password": password}
        )

    def fail_to_log_in(self, times: int) -> None:
        for _ in range(times):
            self.log_in(password="wrong-password")

    def test_account_is_locked_after_too_many_failed_attempts(self) -> None:
        self.fail_to_log_in(settings.AXES_FAILURE_LIMIT)
        response = self.log_in()

        self.assertEqual(response.status_code, 429)
        self.assertTemplateUsed(response, "registration/lockout.html")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_lock_does_not_affect_other_accounts(self) -> None:
        self.fail_to_log_in(settings.AXES_FAILURE_LIMIT)

        self.assertRedirects(self.log_in("jan"), reverse("tasks:index"))

    def test_successful_login_resets_failed_attempts(self) -> None:
        for _ in range(2):
            self.fail_to_log_in(settings.AXES_FAILURE_LIMIT - 1)
            self.assertRedirects(self.log_in(), reverse("tasks:index"))
            self.client.logout()

    def test_wrong_password_is_not_saved_in_the_log(self) -> None:
        self.fail_to_log_in(1)
        attempt = AccessAttempt.objects.get(username="anna")

        self.assertNotIn("wrong-password", str(vars(attempt)))


class RequestProtectionTests(TestCase):
    def test_csp_allows_scripts_only_from_trusted_sources(self) -> None:
        policy = self.client.get(LOGIN_URL).headers["Content-Security-Policy"]
        directives = dict(
            directive.split(" ", 1) for directive in policy.split("; ")
        )

        self.assertEqual(
            directives["script-src"], f"'self' {settings.BOOTSTRAP_CDN}"
        )
        self.assertEqual(directives["object-src"], "'none'")
        self.assertEqual(directives["frame-ancestors"], "'none'")
        self.assertNotIn("unsafe", policy)

    def test_form_without_csrf_token_is_rejected(self) -> None:
        client = Client(enforce_csrf_checks=True)
        client.force_login(get_user_model().objects.create_user("anna"))
        response = client.post(reverse("tasks:tag-create"), {"name": "evil"})

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Tag.objects.exists())
