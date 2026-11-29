from django.contrib.auth import get_user_model
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from tasks.models import Task


def index(request: HttpRequest) -> HttpResponse:
    num_visits = request.session.get("num_visits", 0) + 1
    request.session["num_visits"] = num_visits

    context = {
        "num_tasks": Task.objects.count(),
        "num_pending_tasks": Task.objects.filter(is_completed=False).count(),
        "num_completed_tasks": Task.objects.filter(is_completed=True).count(),
        "num_workers": get_user_model().objects.count(),
        "num_visits": num_visits,
    }

    return render(request, "tasks/index.html", context=context)
