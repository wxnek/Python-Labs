"""Forms and validation for the library application."""
import re

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from .models import Author, Book, Reader


class StyledFormMixin:
    """Add a consistent CSS class without changing Django's validation."""
    def apply_control_classes(self):
        for field in self.fields.values():
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} form-control".strip()


class BookForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Book
        fields = ("title", "authors", "publisher", "genre", "year", "isbn", "copies_total", "description", "is_active")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "authors": forms.SelectMultiple(attrs={"size": 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_control_classes()

    def clean_year(self):
        year = self.cleaned_data["year"]
        if year < 1450 or year > timezone.localdate().year:
            raise forms.ValidationError("Укажите реальный год издания (не ранее 1450 года).")
        return year

    def clean_isbn(self):
        isbn = re.sub(r"[\s-]", "", self.cleaned_data["isbn"]).upper()
        if not re.fullmatch(r"(?:\d{13}|\d{9}[\dX])", isbn):
            raise forms.ValidationError("ISBN должен содержать 10 или 13 символов (цифры; для ISBN-10 допускается X в конце).")
        duplicates = Book.objects.filter(isbn=isbn)
        if self.instance.pk:
            duplicates = duplicates.exclude(pk=self.instance.pk)
        if duplicates.exists():
            raise forms.ValidationError("Книга с таким ISBN уже существует.")
        return isbn

    def clean_authors(self):
        authors = self.cleaned_data.get("authors")
        if not authors:
            raise forms.ValidationError("Укажите хотя бы одного автора.")
        return authors

    def clean_copies_total(self):
        value = self.cleaned_data["copies_total"]
        if value < 1:
            raise forms.ValidationError("Количество экземпляров должно быть не меньше 1.")
        return value

    def clean(self):
        cleaned_data = super().clean()
        copies_total = cleaned_data.get("copies_total")
        if self.instance.pk and copies_total is not None:
            active_count = self.instance.loans.filter(returned_at__isnull=True).count()
            if copies_total < active_count:
                self.add_error("copies_total", f"Нельзя указать меньше {active_count}: столько экземпляров уже выдано читателям.")
        return cleaned_data


class AuthorForm(StyledFormMixin, forms.ModelForm):
    class Meta:
        model = Author
        fields = ("name", "birth_year", "biography")
        widgets = {"biography": forms.Textarea(attrs={"rows": 4})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_control_classes()

    def clean_birth_year(self):
        year = self.cleaned_data.get("birth_year")
        if year and (year < 1000 or year > timezone.localdate().year):
            raise forms.ValidationError("Укажите корректный год рождения.")
        return year


class SignUpForm(StyledFormMixin, UserCreationForm):
    email = forms.EmailField(label="Электронная почта")
    full_name = forms.CharField(label="ФИО", max_length=180)
    phone = forms.CharField(label="Телефон", max_length=30, required=False)

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "email", "full_name", "phone")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_control_classes()

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        if commit:
            user.save()
            Reader.objects.create(
                user=user,
                full_name=self.cleaned_data["full_name"],
                email=self.cleaned_data["email"],
                phone=self.cleaned_data.get("phone", ""),
            )
        return user
