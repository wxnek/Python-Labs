from django.contrib import admin
from django.db.models import Count

from .forms import AuthorForm, BookForm
from .models import Author, Book, Loan, Reader


class LoanInline(admin.TabularInline):
    model = Loan
    extra = 0
    fields = ("reader", "issued_at", "due_date", "returned_at")
    readonly_fields = ("issued_at",)


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    form = BookForm
    list_display = ("title", "get_authors", "genre", "year", "isbn", "copies_total", "is_active")
    list_filter = ("genre", "year", "is_active", "publisher")
    search_fields = ("title", "isbn", "publisher", "authors__name")
    filter_horizontal = ("authors",)
    ordering = ("title",)
    list_per_page = 25
    inlines = (LoanInline,)
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        ("Основная информация", {"fields": ("title", "authors", "genre", "year", "isbn")}),
        ("Издание и фонд", {"fields": ("publisher", "copies_total", "is_active")}),
        ("Описание", {"fields": ("description",)}),
        ("Служебные даты", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("authors")

    @admin.display(description="Авторы")
    def get_authors(self, obj):
        return ", ".join(author.name for author in obj.authors.all())


@admin.register(Author)
class AuthorAdmin(admin.ModelAdmin):
    form = AuthorForm
    list_display = ("name", "birth_year", "get_books_count")
    search_fields = ("name", "biography", "books__title")
    list_filter = ("birth_year",)
    ordering = ("name",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(books_count=Count("books", distinct=True))

    @admin.display(description="Книг")
    def get_books_count(self, obj):
        return obj.books_count


@admin.register(Reader)
class ReaderAdmin(admin.ModelAdmin):
    list_display = ("full_name", "card_number", "email", "phone", "registered_at", "user")
    search_fields = ("full_name", "card_number", "email", "phone", "user__username")
    list_filter = ("registered_at",)
    readonly_fields = ("card_number", "registered_at")
    list_select_related = ("user",)


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("book", "reader", "issued_at", "due_date", "returned_at", "get_status")
    list_filter = ("issued_at", "due_date", "returned_at")
    search_fields = ("book__title", "reader__full_name", "reader__card_number")
    date_hierarchy = "issued_at"
    list_select_related = ("book", "reader", "issued_by")
    readonly_fields = ("issued_at",)

    @admin.display(description="Статус")
    def get_status(self, obj):
        return obj.status
