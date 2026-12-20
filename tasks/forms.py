from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone

from tasks.models import Tag, Task


class LoginForm(AuthenticationForm):
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        label="Remember me",
    )


class SearchForm(forms.Form):
    query = forms.CharField(
        max_length=255,
        required=False,
        widget=forms.TextInput(
            attrs={"type": "search", "class": "form-control"},
        ),
    )

    def __init__(self, *args, search_label: str = "name", **kwargs) -> None:
        super().__init__(*args, **kwargs)
        label = f"Search by {search_label}"
        self.fields["query"].widget.attrs["placeholder"] = label
        self.fields["query"].widget.attrs["aria-label"] = label


class TaskForm(forms.ModelForm):
    assignees = forms.ModelMultipleChoiceField(
        queryset=get_user_model().objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )
    tags = forms.ModelMultipleChoiceField(
        queryset=Tag.objects.all(),
        widget=forms.CheckboxSelectMultiple,
        required=False,
    )

    class Meta:
        model = Task
        fields = (
            "name",
            "description",
            "task_type",
            "priority",
            "deadline",
            "assignees",
            "tags",
        )
        widgets = {
            "name": forms.TextInput(attrs={"autocomplete": "off"}),
            "deadline": forms.DateInput(attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_deadline(self):
        deadline = self.cleaned_data["deadline"]
        deadline_changed = "deadline" in self.changed_data
        is_new_task = self.instance.pk is None
        if (
            (is_new_task or deadline_changed)
            and deadline < timezone.localdate()
        ):
            raise forms.ValidationError("The deadline cannot be in the past.")
        return deadline


class WorkerCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = UserCreationForm.Meta.fields + (
            "first_name",
            "last_name",
            "email",
            "position",
        )


class WorkerUpdateForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ("first_name", "last_name", "email", "position")
