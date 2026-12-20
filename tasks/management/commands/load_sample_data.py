from datetime import timedelta
from typing import NamedTuple

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from tasks.models import Position, Tag, Task, TaskType


class SampleWorker(NamedTuple):
    username: str
    first_name: str
    last_name: str
    position: str


class SampleTask(NamedTuple):
    name: str
    description: str
    task_type: str
    priority: str
    days_left: int
    assignees: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    is_completed: bool = False


WORKERS = (
    SampleWorker("anna.nowak", "Anna", "Nowak", "Developer"),
    SampleWorker("jan.kowalski", "Jan", "Kowalski", "QA"),
    SampleWorker("maria.garcia", "Maria", "Garcia", "Designer"),
    SampleWorker("olivia.smith", "Olivia", "Smith", "Project Manager"),
    SampleWorker("peter.brown", "Peter", "Brown", "DevOps"),
)

TASKS = (
    SampleTask(
        "Fix login redirect loop",
        "Signing in sends some users back to the login page.",
        "Bug", Task.Priority.URGENT, -2,
        ("anna.nowak", "jan.kowalski"), ("backend", "security"),
    ),
    SampleTask(
        "Restore nightly database backups",
        "The last two backups failed because the disk was full.",
        "Maintenance", Task.Priority.URGENT, 0,
        ("peter.brown",), ("database",),
    ),
    SampleTask(
        "Correct totals in the monthly report",
        "Cancelled orders are still counted in the summary.",
        "Bug", Task.Priority.HIGH, 1,
        ("anna.nowak",), ("backend",),
    ),
    SampleTask(
        "Add export to CSV",
        "Managers want to open the task list in a spreadsheet.",
        "New feature", Task.Priority.HIGH, 3,
        ("anna.nowak", "olivia.smith"), ("backend",),
    ),
    SampleTask(
        "Test checkout on mobile devices",
        "Cover small screens and slow connections.",
        "QA", Task.Priority.MEDIUM, 4,
        ("jan.kowalski",), ("frontend", "mobile"),
    ),
    SampleTask(
        "Redesign the dashboard",
        "Prepare two layout options for the next review.",
        "New feature", Task.Priority.MEDIUM, 7,
        ("maria.garcia",), ("frontend",),
    ),
    SampleTask(
        "Remove duplicated form validation",
        "Keep the rules in one place and cover them with tests.",
        "Refactoring", Task.Priority.LOW, 10,
        ("anna.nowak",), ("backend",),
    ),
    SampleTask(
        "Upgrade the staging server",
        "Install system updates and check that all services start.",
        "Maintenance", Task.Priority.MEDIUM, 12,
        ("peter.brown",), ("security",),
    ),
    SampleTask(
        "Plan the next release",
        "Agree on the scope and dates with the team.",
        "Planning", Task.Priority.HIGH, 14,
        ("olivia.smith", "maria.garcia"),
    ),
    SampleTask(
        "Improve color contrast",
        "Some labels are hard to read on a light background.",
        "Bug", Task.Priority.LOW, 18,
        (), ("frontend",),
    ),
    SampleTask(
        "Write onboarding guide",
        "Describe how a new developer starts the project.",
        "Planning", Task.Priority.LOW, 21,
        ("olivia.smith",),
    ),
    SampleTask(
        "Add search to the worker list",
        "Workers can be found by a part of their username.",
        "New feature", Task.Priority.MEDIUM, -5,
        ("anna.nowak",), ("backend", "frontend"), True,
    ),
    SampleTask(
        "Speed up the task list page",
        "Load related records with fewer database queries.",
        "Refactoring", Task.Priority.HIGH, -8,
        ("anna.nowak", "peter.brown"), ("database",), True,
    ),
    SampleTask(
        "Check password reset emails",
        "Confirm that the link expires after one use.",
        "QA", Task.Priority.MEDIUM, -11,
        ("jan.kowalski",), ("security",), True,
    ),
)


class Command(BaseCommand):
    help = "Add sample workers and tasks"  # noqa: VNE003

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        num_workers = sum(self.add_worker(worker) for worker in WORKERS)
        num_tasks = sum(self.add_task(task) for task in TASKS)
        self.stdout.write(
            self.style.SUCCESS(
                f"Added {num_workers} workers and {num_tasks} tasks."
            )
        )

    @staticmethod
    def add_worker(sample: SampleWorker) -> bool:
        """Create a worker who cannot sign in, because no password is set."""
        workers = get_user_model().objects
        if workers.filter(username=sample.username).exists():
            return False

        position, _ = Position.objects.get_or_create(name=sample.position)
        workers.create_user(
            username=sample.username,
            email=f"{sample.username}@example.com",
            first_name=sample.first_name,
            last_name=sample.last_name,
            position=position,
        )
        return True

    @staticmethod
    def add_task(sample: SampleTask) -> bool:
        if Task.objects.filter(name=sample.name).exists():
            return False

        task_type, _ = TaskType.objects.get_or_create(name=sample.task_type)
        task = Task.objects.create(
            name=sample.name,
            description=sample.description,
            deadline=timezone.localdate() + timedelta(days=sample.days_left),
            is_completed=sample.is_completed,
            priority=sample.priority,
            task_type=task_type,
        )
        task.assignees.set(
            get_user_model().objects.filter(username__in=sample.assignees)
        )
        task.tags.set(
            Tag.objects.get_or_create(name=name)[0] for name in sample.tags
        )
        return True
