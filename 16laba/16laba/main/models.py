"""Data models for the library domain."""
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


def generate_card_number() -> str:
    return f"LIB-{uuid4().hex[:10].upper()}"


def default_due_date():
    return timezone.localdate() + timedelta(days=14)


class Author(models.Model):
    name = models.CharField("Имя автора", max_length=160, unique=True)
    biography = models.TextField("Биография", blank=True)
    birth_year = models.PositiveSmallIntegerField("Год рождения", null=True, blank=True)
    created_at = models.DateTimeField("Добавлен", auto_now_add=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "автор"
        verbose_name_plural = "авторы"

    def __str__(self) -> str:
        return self.name


class Book(models.Model):
    class Genre(models.TextChoices):
        FICTION = "fiction", "Художественная литература"
        FANTASY = "fantasy", "Фэнтези"
        DETECTIVE = "detective", "Детектив"
        SCIENCE = "science", "Научная литература"
        CLASSIC = "classic", "Классика"
        EDUCATION = "education", "Учебная литература"
        HISTORY = "history", "История"
        OTHER = "other", "Другое"

    title = models.CharField("Название", max_length=220)
    authors = models.ManyToManyField(Author, related_name="books", verbose_name="Авторы")
    publisher = models.CharField("Издательство", max_length=160, blank=True)
    genre = models.CharField("Жанр", max_length=20, choices=Genre.choices, default=Genre.OTHER)
    year = models.PositiveSmallIntegerField("Год издания")
    isbn = models.CharField("ISBN", max_length=17, unique=True)
    copies_total = models.PositiveSmallIntegerField("Всего экземпляров", default=1)
    description = models.TextField("Описание", blank=True)
    is_active = models.BooleanField("Показывать в каталоге", default=True)
    created_at = models.DateTimeField("Добавлена", auto_now_add=True)
    updated_at = models.DateTimeField("Изменена", auto_now=True)

    class Meta:
        ordering = ("title",)
        verbose_name = "книга"
        verbose_name_plural = "книги"
        constraints = [
            models.CheckConstraint(condition=Q(copies_total__gte=1), name="book_copies_total_positive"),
        ]
        indexes = [
            models.Index(fields=("title",), name="book_title_idx"),
            models.Index(fields=("genre", "year"), name="book_genre_year_idx"),
        ]

    def __str__(self) -> str:
        return self.title

    @property
    def available_copies(self) -> int:
        """Available copies; uses an annotation when the caller supplied one."""
        active_count = getattr(self, "active_loans_count", None)
        if active_count is None:
            active_count = self.loans.filter(returned_at__isnull=True).count()
        return max(self.copies_total - active_count, 0)

    def clean(self):
        super().clean()
        current_year = timezone.localdate().year
        if self.year and not 1450 <= self.year <= current_year:
            raise ValidationError({"year": f"Год издания должен быть от 1450 до {current_year}."})
        if self.copies_total is not None and self.copies_total < 1:
            raise ValidationError({"copies_total": "У книги должен быть хотя бы один экземпляр."})
        if self.pk and self.copies_total is not None:
            active_count = self.loans.filter(returned_at__isnull=True).count()
            if self.copies_total < active_count:
                raise ValidationError({"copies_total": f"Нельзя уменьшить фонд ниже числа выданных экземпляров ({active_count})."})


class Reader(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reader_profile",
        null=True,
        blank=True,
        verbose_name="Учётная запись",
    )
    card_number = models.CharField("Номер читательского билета", max_length=20, unique=True, default=generate_card_number)
    full_name = models.CharField("ФИО", max_length=180)
    email = models.EmailField("Электронная почта", blank=True)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    registered_at = models.DateTimeField("Дата регистрации", auto_now_add=True)

    class Meta:
        ordering = ("full_name",)
        verbose_name = "читатель"
        verbose_name_plural = "читатели"

    def __str__(self) -> str:
        return f"{self.full_name} ({self.card_number})"


class Loan(models.Model):
    reader = models.ForeignKey(Reader, on_delete=models.PROTECT, related_name="loans", verbose_name="Читатель")
    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="loans", verbose_name="Книга")
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="issued_library_loans",
        null=True,
        blank=True,
        verbose_name="Оформил",
    )
    issued_at = models.DateField("Дата выдачи", default=timezone.localdate)
    due_date = models.DateField("Вернуть до", default=default_due_date)
    returned_at = models.DateField("Дата возврата", null=True, blank=True)
    note = models.CharField("Примечание", max_length=240, blank=True)

    class Meta:
        ordering = ("-issued_at", "-id")
        verbose_name = "выдача"
        verbose_name_plural = "выдачи"
        constraints = [
            models.CheckConstraint(condition=Q(due_date__gte=models.F("issued_at")), name="loan_due_after_issue"),
            models.CheckConstraint(
                condition=Q(returned_at__isnull=True) | Q(returned_at__gte=models.F("issued_at")),
                name="loan_return_after_issue",
            ),
            models.UniqueConstraint(
                fields=("reader", "book"),
                condition=Q(returned_at__isnull=True),
                name="one_active_loan_per_reader_book",
            ),
        ]
        indexes = [
            models.Index(fields=("returned_at", "due_date"), name="loan_due_status_idx"),
            models.Index(fields=("reader", "issued_at"), name="loan_reader_date_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.book} — {self.reader}"

    @property
    def is_overdue(self) -> bool:
        return self.returned_at is None and self.due_date < timezone.localdate()

    @property
    def status(self) -> str:
        if self.returned_at:
            return "Возвращена"
        if self.is_overdue:
            return "Просрочена"
        return "На руках"

    def clean(self):
        super().clean()
        if self.due_date and self.issued_at and self.due_date < self.issued_at:
            raise ValidationError({"due_date": "Срок возврата не может быть раньше даты выдачи."})
        if self.returned_at and self.issued_at and self.returned_at < self.issued_at:
            raise ValidationError({"returned_at": "Дата возврата не может быть раньше даты выдачи."})
        if self.book_id and self.reader_id and self.returned_at is None:
            active_loans = Loan.objects.filter(book_id=self.book_id, returned_at__isnull=True).exclude(pk=self.pk)
            if active_loans.filter(reader_id=self.reader_id).exists():
                raise ValidationError("У читателя уже есть невозвращённый экземпляр этой книги.")
            if active_loans.count() >= self.book.copies_total:
                raise ValidationError("Свободных экземпляров этой книги сейчас нет.")
