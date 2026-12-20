from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import (
    LoginRequiredMixin,
    UserPassesTestMixin,
)
from django.contrib.auth.views import LoginView
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError, QuerySet
from django.forms import Form, ModelForm
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import generic
from django.views.decorators.http import require_POST

from tasks.forms import (
    LoginForm,
    SearchForm,
    TaskForm,
    WorkerCreationForm,
    WorkerUpdateForm,
)
from tasks.models import Position, Tag, Task, TaskType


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


class SearchMixin:
    """Filter a list view by the text typed in the search box."""

    search_field = "name"

    def get_queryset(self) -> QuerySet:
        queryset = super().get_queryset()
        self.search_form = SearchForm(
            self.request.GET,
            search_label=self.search_field,
        )
        if self.search_form.is_valid():
            query = self.search_form.cleaned_data["query"]
            lookup = f"{self.search_field}__icontains"
            return queryset.filter(**{lookup: query})
        return queryset

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context["search_form"] = self.search_form
        return context


class TaskListView(LoginRequiredMixin, SearchMixin, generic.ListView):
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


class WorkerListView(LoginRequiredMixin, SearchMixin, generic.ListView):
    model = get_user_model()
    search_field = "username"
    paginate_by = 10
    queryset = get_user_model().objects.select_related("position")


class WorkerDetailView(LoginRequiredMixin, generic.DetailView):
    model = get_user_model()
    queryset = get_user_model().objects.select_related("position")

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        tasks = self.object.tasks.select_related("task_type")
        context["pending_tasks"] = tasks.filter(is_completed=False)
        context["completed_tasks"] = tasks.filter(is_completed=True)
        return context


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


class NamedModelMixin(LoginRequiredMixin):
    """Shared behaviour for simple models that only have a name."""

    url_name = ""

    def get_success_url(self) -> str:
        return reverse(f"tasks:{self.url_name}-list")

    def get_context_data(self, **kwargs) -> dict:
        context = super().get_context_data(**kwargs)
        context["model_name"] = self.model._meta.verbose_name
        context["model_name_plural"] = self.model._meta.verbose_name_plural
        for action in ("list", "create", "update", "delete"):
            context[f"{action}_url"] = f"tasks:{self.url_name}-{action}"
        return context


class NamedModelListView(NamedModelMixin, SearchMixin, generic.ListView):
    template_name = "tasks/named_model_list.html"
    paginate_by = 10


class NamedModelFormMixin(NamedModelMixin, SuccessMessageMixin):
    template_name = "tasks/named_model_form.html"
    fields = ("name",)
    success_message = '"%(name)s" was saved.'

    def get_form(self, form_class: type[ModelForm] | None = None) -> ModelForm:
        form = super().get_form(form_class)
        form.fields["name"].widget.attrs["autocomplete"] = "off"
        return form


class NamedModelCreateView(NamedModelFormMixin, generic.CreateView):
    pass


class NamedModelUpdateView(NamedModelFormMixin, generic.UpdateView):
    pass


class NamedModelDeleteView(NamedModelMixin, generic.DeleteView):
    template_name = "tasks/named_model_confirm_delete.html"

    def form_valid(self, form: Form) -> HttpResponse:
        name = self.object.name
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                f'"{name}" cannot be deleted because some tasks use it.',
            )
            return redirect(self.get_success_url())
        messages.success(self.request, f'"{name}" was deleted.')
        return response


class PositionListView(NamedModelListView):
    model = Position
    url_name = "position"


class PositionCreateView(NamedModelCreateView):
    model = Position
    url_name = "position"


class PositionUpdateView(NamedModelUpdateView):
    model = Position
    url_name = "position"


class PositionDeleteView(NamedModelDeleteView):
    model = Position
    url_name = "position"


class TaskTypeListView(NamedModelListView):
    model = TaskType
    url_name = "task-type"


class TaskTypeCreateView(NamedModelCreateView):
    model = TaskType
    url_name = "task-type"


class TaskTypeUpdateView(NamedModelUpdateView):
    model = TaskType
    url_name = "task-type"


class TaskTypeDeleteView(NamedModelDeleteView):
    model = TaskType
    url_name = "task-type"


class TagListView(NamedModelListView):
    model = Tag
    url_name = "tag"


class TagCreateView(NamedModelCreateView):
    model = Tag
    url_name = "tag"


class TagUpdateView(NamedModelUpdateView):
    model = Tag
    url_name = "tag"


class TagDeleteView(NamedModelDeleteView):
    model = Tag
    url_name = "tag"
