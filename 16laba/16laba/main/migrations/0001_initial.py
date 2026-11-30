# Generated for the initial version of the library domain models.
import django.db.models.deletion
import django.utils.timezone
import main.models
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="Author",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160, unique=True, verbose_name="Имя автора")),
                ("biography", models.TextField(blank=True, verbose_name="Биография")),
                ("birth_year", models.PositiveSmallIntegerField(blank=True, null=True, verbose_name="Год рождения")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Добавлен")),
            ],
            options={"verbose_name": "автор", "verbose_name_plural": "авторы", "ordering": ("name",)},
        ),
        migrations.CreateModel(
            name="Reader",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("card_number", models.CharField(default=main.models.generate_card_number, max_length=20, unique=True, verbose_name="Номер читательского билета")),
                ("full_name", models.CharField(max_length=180, verbose_name="ФИО")),
                ("email", models.EmailField(blank=True, max_length=254, verbose_name="Электронная почта")),
                ("phone", models.CharField(blank=True, max_length=30, verbose_name="Телефон")),
                ("registered_at", models.DateTimeField(auto_now_add=True, verbose_name="Дата регистрации")),
                ("user", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="reader_profile", to=settings.AUTH_USER_MODEL, verbose_name="Учётная запись")),
            ],
            options={"verbose_name": "читатель", "verbose_name_plural": "читатели", "ordering": ("full_name",)},
        ),
        migrations.CreateModel(
            name="Book",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=220, verbose_name="Название")),
                ("publisher", models.CharField(blank=True, max_length=160, verbose_name="Издательство")),
                ("genre", models.CharField(choices=[("fiction", "Художественная литература"), ("fantasy", "Фэнтези"), ("detective", "Детектив"), ("science", "Научная литература"), ("classic", "Классика"), ("education", "Учебная литература"), ("history", "История"), ("other", "Другое")], default="other", max_length=20, verbose_name="Жанр")),
                ("year", models.PositiveSmallIntegerField(verbose_name="Год издания")),
                ("isbn", models.CharField(max_length=17, unique=True, verbose_name="ISBN")),
                ("copies_total", models.PositiveSmallIntegerField(default=1, verbose_name="Всего экземпляров")),
                ("description", models.TextField(blank=True, verbose_name="Описание")),
                ("is_active", models.BooleanField(default=True, verbose_name="Показывать в каталоге")),
                ("created_at", models.DateTimeField(auto_now_add=True, verbose_name="Добавлена")),
                ("updated_at", models.DateTimeField(auto_now=True, verbose_name="Изменена")),
                ("authors", models.ManyToManyField(related_name="books", to="main.author", verbose_name="Авторы")),
            ],
            options={"verbose_name": "книга", "verbose_name_plural": "книги", "ordering": ("title",)},
        ),
        migrations.CreateModel(
            name="Loan",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("issued_at", models.DateField(default=django.utils.timezone.localdate, verbose_name="Дата выдачи")),
                ("due_date", models.DateField(default=main.models.default_due_date, verbose_name="Вернуть до")),
                ("returned_at", models.DateField(blank=True, null=True, verbose_name="Дата возврата")),
                ("note", models.CharField(blank=True, max_length=240, verbose_name="Примечание")),
                ("book", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="loans", to="main.book", verbose_name="Книга")),
                ("issued_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="issued_library_loans", to=settings.AUTH_USER_MODEL, verbose_name="Оформил")),
                ("reader", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="loans", to="main.reader", verbose_name="Читатель")),
            ],
            options={"verbose_name": "выдача", "verbose_name_plural": "выдачи", "ordering": ("-issued_at", "-id")},
        ),
        migrations.AddConstraint(
            model_name="book",
            constraint=models.CheckConstraint(condition=models.Q(("copies_total__gte", 1)), name="book_copies_total_positive"),
        ),
        migrations.AddIndex(model_name="book", index=models.Index(fields=["title"], name="book_title_idx")),
        migrations.AddIndex(model_name="book", index=models.Index(fields=["genre", "year"], name="book_genre_year_idx")),
        migrations.AddConstraint(
            model_name="loan",
            constraint=models.CheckConstraint(condition=models.Q(("due_date__gte", models.F("issued_at"))), name="loan_due_after_issue"),
        ),
        migrations.AddConstraint(
            model_name="loan",
            constraint=models.CheckConstraint(condition=models.Q(("returned_at__isnull", True)) | models.Q(("returned_at__gte", models.F("issued_at"))), name="loan_return_after_issue"),
        ),
        migrations.AddConstraint(
            model_name="loan",
            constraint=models.UniqueConstraint(condition=models.Q(("returned_at__isnull", True)), fields=("reader", "book"), name="one_active_loan_per_reader_book"),
        ),
        migrations.AddIndex(model_name="loan", index=models.Index(fields=["returned_at", "due_date"], name="loan_due_status_idx")),
        migrations.AddIndex(model_name="loan", index=models.Index(fields=["reader", "issued_at"], name="loan_reader_date_idx")),
    ]
