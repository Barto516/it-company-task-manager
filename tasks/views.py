from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.auth.views import LoginView
from django.contrib.messages.views import SuccessMessageMixin
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.views import generic
from django.views.decorators.http import require_POST

from tasks.forms import (
    LoginForm,
    TaskForm,
    WorkerCreationForm,
    WorkerUpdateForm,
)
from tasks.models import Task


class TaskManagerLoginView(LoginView):
    form_class = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form: LoginForm) -> HttpResponse:
        response = super().form_valid(form)
        if not form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(0)
        return response


@login_required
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


class TaskListView(LoginRequiredMixin, generic.ListView):
    model = Task
    paginate_by = 10
    queryset = Task.objects.select_related("task_type").prefetch_related(
        "assignees"
    )


class TaskDetailView(LoginRequiredMixin, generic.DetailView):
    model = Task
    queryset = Task.objects.select_related("task_type").prefetch_related(
        "assignees", "tags"
    )


class TaskCreateView(
    LoginRequiredMixin,
    SuccessMessageMixin,
    generic.CreateView,
):
    model = Task
    form_class = TaskForm
    success_message = 'Task "%(name)s" was created.'


class TaskUpdateView(
    LoginRequiredMixin,
    SuccessMessageMixin,
    generic.UpdateView,
):
    model = Task
    form_class = TaskForm
    success_message = 'Task "%(name)s" was updated.'


class TaskDeleteView(
    LoginRequiredMixin,
    SuccessMessageMixin,
    generic.DeleteView,
):
    model = Task
    success_url = reverse_lazy("tasks:task-list")
    success_message = "Task was deleted."


@login_required
@require_POST
def toggle_task_completion(request: HttpRequest, pk: int) -> HttpResponse:
    task = get_object_or_404(Task, pk=pk)
    task.is_completed = not task.is_completed
    task.save(update_fields=["is_completed"])
    status = "completed" if task.is_completed else "reopened"
    messages.success(request, f'Task "{task.name}" was {status}.')
    return redirect(task)


@login_required
@require_POST
def toggle_task_assignment(request: HttpRequest, pk: int) -> HttpResponse:
    task = get_object_or_404(Task, pk=pk)
    if task.assignees.filter(pk=request.user.pk).exists():
        task.assignees.remove(request.user)
        messages.success(request, "You were removed from this task.")
    else:
        task.assignees.add(request.user)
        messages.success(request, "You were assigned to this task.")
    return redirect(task)


class AccountOwnerOrSuperuserMixin(UserPassesTestMixin):
    def test_func(self) -> bool:
        user = self.request.user
        return user.is_superuser or user.pk == self.kwargs["pk"]


class WorkerListView(LoginRequiredMixin, generic.ListView):
    model = get_user_model()
    paginate_by = 10
    queryset = get_user_model().objects.select_related("position")


class WorkerDetailView(LoginRequiredMixin, generic.DetailView):
    model = get_user_model()
    queryset = (
        get_user_model()
        .objects.select_related("position")
        .prefetch_related("tasks__task_type")
    )


class WorkerCreateView(
    LoginRequiredMixin,
    SuccessMessageMixin,
    generic.CreateView,
):
    model = get_user_model()
    form_class = WorkerCreationForm
    success_message = 'Worker "%(username)s" was created.'


class WorkerUpdateView(
    LoginRequiredMixin,
    AccountOwnerOrSuperuserMixin,
    SuccessMessageMixin,
    generic.UpdateView,
):
    model = get_user_model()
    form_class = WorkerUpdateForm
    success_message = "Worker profile was updated."


class WorkerDeleteView(
    LoginRequiredMixin,
    AccountOwnerOrSuperuserMixin,
    SuccessMessageMixin,
    generic.DeleteView,
):
    model = get_user_model()
    success_url = reverse_lazy("tasks:worker-list")
    success_message = "Worker was deleted."
