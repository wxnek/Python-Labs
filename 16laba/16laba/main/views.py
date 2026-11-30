"""Views: function-based book CRUD plus class-based author CRUD."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Avg, Count, F, Max, Prefetch, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin

from .forms import AuthorForm, BookForm, SignUpForm
from .models import Author, Book, Loan, Reader
from .services import (
    AlreadyReturnedError,
    BookUnavailableError,
    DuplicateActiveLoanError,
    issue_book as issue_book_service,
    return_book as return_book_service,
)


def staff_required(view_func):
    """Require authentication and staff privileges for catalogue management."""
    @wraps(view_func)
    @login_required
    def wrapped(request, *args, **kwargs):
        if not (request.user.is_staff or request.user.is_superuser):
            raise PermissionDenied("Управление библиотекой доступно только администраторам.")
        return view_func(request, *args, **kwargs)
    return wrapped


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Permission mixin shared by class-based author CRUD views."""
    login_url = "login"

    def test_func(self):
        return self.request.user.is_staff or self.request.user.is_superuser

# ---------- General pages ----------
def home(request):
    today = timezone.localdate()
    context = {
        "books_count": Book.objects.filter(is_active=True).count(),
        "authors_count": Author.objects.count(),
        "readers_count": Reader.objects.count(),
        "active_loans_count": Loan.objects.filter(returned_at__isnull=True).count(),
        "overdue_count": Loan.objects.filter(returned_at__isnull=True, due_date__lt=today).count(),
        "recent_books": Book.objects.filter(is_active=True).annotate(active_loans_count=Count("loans", filter=Q(loans__returned_at__isnull=True), distinct=True)).prefetch_related("authors").order_by("-created_at")[:6],
    }
    return render(request, "main/index.html", context)


def signup(request):
    if request.user.is_authenticated:
        return redirect("home")
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Аккаунт создан. Читательский билет оформлен автоматически.")
            return redirect("home")
    else:
        form = SignUpForm()
    return render(request, "registration/signup.html", {"form": form})


# ---------- Books: Function-Based Views (complete CRUD) ----------
def book_list(request):
    today = timezone.localdate()
    active_loans = Count("loans", filter=Q(loans__returned_at__isnull=True), distinct=True)
    books = (
        Book.objects.all()
        .exclude(is_active=False)
        .annotate(active_loans_count=active_loans)
        .annotate(available_stock=F("copies_total") - F("active_loans_count"))
        .prefetch_related("authors")
    )

    query = request.GET.get("q", "").strip()
    genre = request.GET.get("genre", "").strip()
    availability = request.GET.get("availability", "").strip()
    year_from = request.GET.get("year_from", "").strip()
    sort = request.GET.get("sort", "title")

    if query:
        books = books.filter(
            Q(title__icontains=query)
            | Q(isbn__icontains=query)
            | Q(publisher__icontains=query)
            | Q(authors__name__icontains=query)
        ).distinct()
    if genre:
        books = books.filter(genre=genre)
    if availability == "available":
        books = books.filter(available_stock__gt=0)
    elif availability == "unavailable":
        books = books.filter(available_stock__lte=0)
    if year_from:
        try:
            books = books.filter(year__gte=int(year_from))
        except ValueError:
            messages.warning(request, "Год фильтра должен быть целым числом.")
            year_from = ""

    sort_options = {
        "title": "title",
        "-title": "-title",
        "year": "year",
        "-year": "-year",
        "newest": "-created_at",
    }
    books = books.order_by(sort_options.get(sort, "title"), "title")
    page_obj = Paginator(books, 10).get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "books": page_obj.object_list,
        "query": query,
        "selected_genre": genre,
        "availability": availability,
        "year_from": year_from,
        "sort": sort if sort in sort_options else "title",
        "genres": Book.Genre.choices,
        "today": today,
    }
    return render(request, "main/book_list.html", context)


def book_detail(request, pk):
    book = get_object_or_404(
        Book.objects.annotate(active_loans_count=Count("loans", filter=Q(loans__returned_at__isnull=True), distinct=True))
        .prefetch_related("authors"),
        pk=pk,
        is_active=True,
    )
    recent_loans = None
    if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser):
        recent_loans = book.loans.select_related("reader").order_by("-issued_at")[:5]
    return render(request, "main/book_detail.html", {"book": book, "recent_loans": recent_loans})


@staff_required
def book_create(request):
    if request.method == "POST":
        form = BookForm(request.POST)
        if form.is_valid():
            book = form.save()
            messages.success(request, f"Книга «{book.title}» добавлена в каталог.")
            return redirect("book_detail", pk=book.pk)
    else:
        form = BookForm()
    return render(request, "main/book_form.html", {"form": form, "page_title": "Добавить книгу"})


@staff_required
def book_update(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if request.method == "POST":
        form = BookForm(request.POST, instance=book)
        if form.is_valid():
            book = form.save()
            messages.success(request, f"Изменения книги «{book.title}» сохранены.")
            return redirect("book_detail", pk=book.pk)
    else:
        form = BookForm(instance=book)
    return render(request, "main/book_form.html", {"form": form, "book": book, "page_title": "Редактировать книгу"})


@staff_required
def book_delete(request, pk):
    book = get_object_or_404(Book, pk=pk)
    if request.method == "POST":
        title = book.title
        if book.loans.exists():
            # Keep loan history intact; hide the book from the public catalogue instead.
            book.is_active = False
            book.save(update_fields=("is_active", "updated_at"))
            messages.info(request, f"Книга «{title}» скрыта: у неё есть история выдач.")
        else:
            book.delete()
            messages.success(request, f"Книга «{title}» удалена.")
        return redirect("book_list")
    return render(request, "main/book_confirm_delete.html", {"book": book})


# ---------- Authors: Class-Based Views ----------
class AuthorListView(ListView):
    model = Author
    template_name = "main/author_list.html"
    context_object_name = "authors"
    paginate_by = 12

    def get_queryset(self):
        queryset = Author.objects.all().annotate(books_count=Count("books")).prefetch_related("books")
        query = self.request.GET.get("q", "").strip()
        if query:
            queryset = queryset.filter(Q(name__icontains=query) | Q(biography__icontains=query))
        return queryset.order_by("name")


class AuthorDetailView(DetailView):
    model = Author
    template_name = "main/author_detail.html"
    context_object_name = "author"

    def get_queryset(self):
        books = Book.objects.annotate(
            active_loans_count=Count("loans", filter=Q(loans__returned_at__isnull=True), distinct=True)
        )
        return Author.objects.prefetch_related(Prefetch("books", queryset=books))


class AuthorCreateView(StaffRequiredMixin, CreateView):
    model = Author
    form_class = AuthorForm
    template_name = "main/author_form.html"
    success_url = reverse_lazy("author_list")

    def form_valid(self, form):
        messages.success(self.request, "Автор добавлен.")
        return super().form_valid(form)


class AuthorUpdateView(StaffRequiredMixin, UpdateView):
    model = Author
    form_class = AuthorForm
    template_name = "main/author_form.html"
    success_url = reverse_lazy("author_list")

    def form_valid(self, form):
        messages.success(self.request, "Данные автора обновлены.")
        return super().form_valid(form)


class AuthorDeleteView(StaffRequiredMixin, DeleteView):
    model = Author
    template_name = "main/author_confirm_delete.html"
    success_url = reverse_lazy("author_list")

    def form_valid(self, form):
        messages.success(self.request, "Автор удалён из каталога.")
        return super().form_valid(form)


# ---------- Readers and loans ----------
@staff_required
def reader_list(request):
    readers = Reader.objects.select_related("user").annotate(loans_count=Count("loans")).order_by("full_name")
    query = request.GET.get("q", "").strip()
    if query:
        readers = readers.filter(Q(full_name__icontains=query) | Q(card_number__icontains=query) | Q(email__icontains=query))
    return render(request, "main/reader_list.html", {"readers": readers, "query": query})


def loan_list(request):
    loans = Loan.objects.select_related("reader", "book", "issued_by").prefetch_related("book__authors")
    if not (request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)):
        if not request.user.is_authenticated:
            return redirect("login")
        try:
            loans = loans.filter(reader=request.user.reader_profile)
        except Reader.DoesNotExist:
            loans = loans.none()
    return render(request, "main/loan_list.html", {"loans": loans})


def overdue_list(request):
    today = timezone.localdate()
    loans = Loan.objects.filter(returned_at__isnull=True, due_date__lt=today).select_related("reader", "book")
    if not (request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser)):
        if not request.user.is_authenticated:
            return redirect("login")
        try:
            loans = loans.filter(reader=request.user.reader_profile)
        except Reader.DoesNotExist:
            loans = loans.none()
    return render(request, "main/overdue_list.html", {"loans": loans, "today": today})


@login_required
@require_POST
def issue_book(request, pk):
    try:
        reader = request.user.reader_profile
    except Reader.DoesNotExist:
        messages.error(request, "У аккаунта нет читательского профиля. Обратитесь к администратору.")
        return redirect("book_detail", pk=pk)
    try:
        loan = issue_book_service(reader, pk, issued_by=request.user)
        messages.success(request, f"Книга выдана. Вернуть до {loan.due_date:%d.%m.%Y}.")
    except BookUnavailableError as exc:
        messages.error(request, str(exc))
    except DuplicateActiveLoanError as exc:
        messages.warning(request, str(exc))
    except Book.DoesNotExist:
        messages.error(request, "Книга не найдена или больше недоступна в каталоге.")
    except ValueError as exc:
        messages.error(request, str(exc))
    return redirect("book_detail", pk=pk)


@login_required
@require_POST
def return_loan(request, pk):
    reader = None
    if not (request.user.is_staff or request.user.is_superuser):
        try:
            reader = request.user.reader_profile
        except Reader.DoesNotExist:
            raise PermissionDenied("Для аккаунта не создан читательский профиль.")
    try:
        loan = return_book_service(pk, reader=reader)
        messages.success(request, f"Книга «{loan.book.title}» возвращена.")
    except Loan.DoesNotExist:
        messages.error(request, "Выдача не найдена.")
    except PermissionError as exc:
        raise PermissionDenied(str(exc)) from exc
    except AlreadyReturnedError as exc:
        messages.warning(request, str(exc))
    return redirect("loan_list")


# ---------- Statistics ----------
def statistics(request):
    today = timezone.localdate()
    book_aggregates = Book.objects.aggregate(
        total_books=Count("id"),
        total_copies=Sum("copies_total"),
        average_publication_year=Avg("year"),
        newest_publication_year=Max("year"),
    )
    loan_aggregates = Loan.objects.aggregate(
        total_loans=Count("id"),
        active_loans=Count("id", filter=Q(returned_at__isnull=True)),
        overdue_loans=Count("id", filter=Q(returned_at__isnull=True, due_date__lt=today)),
    )
    popular_books = Book.objects.annotate(loan_count=Count("loans")).order_by("-loan_count", "title")[:5]
    popular_authors = Author.objects.annotate(books_count=Count("books")).order_by("-books_count", "name")[:5]
    context = {
        **book_aggregates,
        **loan_aggregates,
        "readers_count": Reader.objects.count(),
        "authors_count": Author.objects.count(),
        "popular_books": popular_books,
        "popular_authors": popular_authors,
    }
    return render(request, "main/statistics.html", context)
