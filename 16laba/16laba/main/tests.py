"""Integration and unit tests for the library application (20+ checks)."""
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .forms import BookForm
from .models import Author, Book, Loan, Reader
from .services import (
    AlreadyReturnedError,
    BookUnavailableError,
    DuplicateActiveLoanError,
    issue_book,
    return_book,
)


class LibraryTestDataMixin:
    def create_author(self, name="Александр Пушкин"):
        return Author.objects.create(name=name)

    def create_book(self, title="Капитанская дочка", isbn="9785171495248", copies=2, author=None, **kwargs):
        book = Book.objects.create(
            title=title,
            publisher="Эксмо",
            genre=Book.Genre.CLASSIC,
            year=1836,
            isbn=isbn,
            copies_total=copies,
            **kwargs,
        )
        book.authors.add(author or self.create_author())
        return book

    def create_reader(self, username="reader", full_name="Иван Иванов"):
        user = User.objects.create_user(username=username, password="Strong-test-pass-123")
        reader = Reader.objects.create(user=user, full_name=full_name, email=f"{username}@example.test")
        return user, reader


class PublicPagesTests(LibraryTestDataMixin, TestCase):
    def setUp(self):
        self.author = self.create_author()
        self.book = self.create_book(author=self.author)

    def test_01_home_page(self):
        response = self.client.get(reverse("home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Библиотека")
        self.assertEqual(response.context["books_count"], 1)

    def test_02_book_list_page(self):
        response = self.client.get(reverse("book_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.book.title)

    def test_03_book_detail_page_and_related_authors(self):
        response = self.client.get(reverse("book_detail", args=[self.book.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.author.name)

    def test_04_search_by_title(self):
        response = self.client.get(reverse("book_list"), {"q": "Капитанская"})
        self.assertEqual(list(response.context["books"]), [self.book])

    def test_05_search_by_author(self):
        response = self.client.get(reverse("book_list"), {"q": self.author.name})
        self.assertEqual(list(response.context["books"]), [self.book])

    def test_06_filter_by_genre(self):
        response = self.client.get(reverse("book_list"), {"genre": Book.Genre.CLASSIC})
        self.assertEqual(list(response.context["books"]), [self.book])

    def test_07_filter_by_available_stock(self):
        response = self.client.get(reverse("book_list"), {"availability": "available"})
        self.assertEqual(list(response.context["books"]), [self.book])

    def test_08_sorting_by_title(self):
        other = self.create_book("Война и мир", "9785170901230", author=self.author)
        response = self.client.get(reverse("book_list"), {"sort": "-title"})
        self.assertEqual(list(response.context["books"]), [other, self.book])

    def test_09_pagination(self):
        for number in range(12):
            self.create_book(f"Книга {number:02d}", f"978517000{number:04d}", author=self.author)
        response = self.client.get(reverse("book_list"), {"page": 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["books"]), 3)

    def test_10_statistics_page(self):
        response = self.client.get(reverse("statistics"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["total_books"], 1)
        self.assertEqual(response.context["total_copies"], 2)


class AuthenticationAndPermissionsTests(LibraryTestDataMixin, TestCase):
    def setUp(self):
        self.author = self.create_author()
        self.book = self.create_book(author=self.author)
        self.user, self.reader = self.create_reader()
        self.admin = User.objects.create_superuser("admin", "admin@example.test", "Strong-admin-pass-123")

    def test_11_signup_creates_user_and_reader_profile(self):
        response = self.client.post(reverse("signup"), {
            "username": "newreader",
            "email": "newreader@example.test",
            "full_name": "Новый Читатель",
            "phone": "+70000000000",
            "password1": "Very-Strong-pass-567",
            "password2": "Very-Strong-pass-567",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Reader.objects.filter(user__username="newreader").exists())

    def test_12_unauthenticated_user_cannot_open_book_create(self):
        response = self.client.get(reverse("book_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_13_regular_user_cannot_manage_books(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("book_create"))
        self.assertEqual(response.status_code, 403)

    def test_14_admin_can_open_book_create(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("book_create"))
        self.assertEqual(response.status_code, 200)

    def test_15_regular_user_can_borrow_own_book(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("issue_book", args=[self.book.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Loan.objects.filter(reader=self.reader, book=self.book).exists())

    def test_16_regular_user_cannot_return_another_readers_loan(self):
        _, other_reader = self.create_reader("other", "Другой Читатель")
        loan = issue_book(other_reader, self.book.pk)
        self.client.force_login(self.user)
        response = self.client.post(reverse("return_loan", args=[loan.pk]))
        self.assertEqual(response.status_code, 403)


class CrudAndBusinessLogicTests(LibraryTestDataMixin, TestCase):
    def setUp(self):
        self.author = self.create_author()
        self.book = self.create_book(author=self.author)
        self.user, self.reader = self.create_reader()
        self.admin = User.objects.create_superuser("admin", "admin@example.test", "Strong-admin-pass-123")
        self.client.force_login(self.admin)

    def test_17_admin_can_create_book(self):
        response = self.client.post(reverse("book_create"), {
            "title": "Евгений Онегин",
            "authors": [self.author.pk],
            "publisher": "Азбука",
            "genre": Book.Genre.CLASSIC,
            "year": 1833,
            "isbn": "9785389234567",
            "copies_total": 3,
            "description": "Роман в стихах",
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Book.objects.filter(title="Евгений Онегин").exists())

    def test_18_admin_can_update_book(self):
        response = self.client.post(reverse("book_update", args=[self.book.pk]), {
            "title": "Капитанская дочка — новое издание",
            "authors": [self.author.pk],
            "publisher": "Новое издательство",
            "genre": Book.Genre.CLASSIC,
            "year": 1836,
            "isbn": self.book.isbn,
            "copies_total": 4,
            "description": "Обновлённое описание",
            "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.book.refresh_from_db()
        self.assertEqual(self.book.copies_total, 4)

    def test_19_admin_can_delete_book_without_loan_history(self):
        response = self.client.post(reverse("book_delete", args=[self.book.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Book.objects.filter(pk=self.book.pk).exists())

    def test_20_book_with_loan_history_is_archived_not_hard_deleted(self):
        issue_book(self.reader, self.book.pk)
        response = self.client.post(reverse("book_delete", args=[self.book.pk]))
        self.assertEqual(response.status_code, 302)
        self.book.refresh_from_db()
        self.assertFalse(self.book.is_active)

    def test_21_book_form_rejects_invalid_isbn(self):
        form = BookForm(data={
            "title": "Некорректная книга",
            "authors": [self.author.pk],
            "publisher": "Издательство",
            "genre": Book.Genre.OTHER,
            "year": timezone.localdate().year,
            "isbn": "abc",
            "copies_total": 1,
        })
        self.assertFalse(form.is_valid())
        self.assertIn("isbn", form.errors)

    def test_22_loan_records_model_relations(self):
        loan = issue_book(self.reader, self.book.pk)
        loan.refresh_from_db()
        self.assertEqual(loan.reader, self.reader)
        self.assertEqual(loan.book, self.book)

    def test_23_cannot_issue_more_copies_than_stock(self):
        one_copy_book = self.create_book("Одна книга", "9785172222333", copies=1, author=self.author)
        _, second_reader = self.create_reader("second", "Второй Читатель")
        issue_book(self.reader, one_copy_book.pk)
        with self.assertRaises(BookUnavailableError):
            issue_book(second_reader, one_copy_book.pk)

    def test_24_reader_cannot_have_duplicate_active_loan(self):
        issue_book(self.reader, self.book.pk)
        with self.assertRaises(DuplicateActiveLoanError):
            issue_book(self.reader, self.book.pk)

    def test_25_return_book_releases_copy(self):
        loan = issue_book(self.reader, self.book.pk)
        returned = return_book(loan.pk)
        self.assertIsNotNone(returned.returned_at)
        self.assertEqual(self.book.available_copies, self.book.copies_total)

    def test_26_second_return_is_rejected(self):
        loan = issue_book(self.reader, self.book.pk)
        return_book(loan.pk)
        with self.assertRaises(AlreadyReturnedError):
            return_book(loan.pk)

    def test_27_overdue_view_lists_only_overdue_active_loans(self):
        loan = issue_book(self.reader, self.book.pk)
        Loan.objects.filter(pk=loan.pk).update(due_date=timezone.localdate() - timedelta(days=1))
        self.client.force_login(self.user)
        response = self.client.get(reverse("overdue_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.book.title)


class ClassBasedViewsAndOrmTests(LibraryTestDataMixin, TestCase):
    def setUp(self):
        self.author = self.create_author()
        self.book = self.create_book(author=self.author)
        self.admin = User.objects.create_superuser("cbvadmin", "cbvadmin@example.test", "Strong-admin-pass-123")
        self.user, self.reader = self.create_reader("ordinary", "Обычный Читатель")

    def test_28_author_list_is_public(self):
        response = self.client.get(reverse("author_list"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.author.name)

    def test_29_author_create_cbv_is_staff_only(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("author_create"))
        self.assertEqual(response.status_code, 403)

    def test_30_admin_can_create_author_through_cbv(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("author_create"), {
            "name": "Новый Автор",
            "birth_year": 1970,
            "biography": "Биография нового автора.",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Author.objects.filter(name="Новый Автор").exists())

    def test_31_author_update_cbv(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("author_update", args=[self.author.pk]), {
            "name": "Александр Сергеевич Пушкин",
            "birth_year": 1799,
            "biography": "Поэт и писатель.",
        })
        self.assertEqual(response.status_code, 302)
        self.author.refresh_from_db()
        self.assertEqual(self.author.name, "Александр Сергеевич Пушкин")

    def test_32_author_delete_cbv(self):
        another = self.create_author("Автор для удаления")
        self.client.force_login(self.admin)
        response = self.client.post(reverse("author_delete", args=[another.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Author.objects.filter(pk=another.pk).exists())

    def test_33_author_detail_has_prefetched_books(self):
        response = self.client.get(reverse("author_detail", args=[self.author.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.book.title)

    def test_34_prefetch_related_reduces_n_plus_one_queries(self):
        from .orm_examples import books_with_authors_naive, books_with_authors_optimized
        for number in range(4):
            author = self.create_author(f"Тестовый автор {number}")
            self.create_book(f"Тестовая книга {number}", f"97851799999{number:02d}", author=author)
        with CaptureQueriesContext(connection) as naive_queries:
            naive = books_with_authors_naive()
        with CaptureQueriesContext(connection) as optimized_queries:
            optimized = books_with_authors_optimized()
        self.assertEqual([book.pk for book, _ in naive], [book.pk for book, _ in optimized])
        self.assertEqual([len(authors) for _, authors in naive], [len(authors) for _, authors in optimized])
        self.assertGreater(len(naive_queries), len(optimized_queries))
