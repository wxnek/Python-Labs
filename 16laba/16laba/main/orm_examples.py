"""Small examples used to explain the N+1 query problem during the defence."""
from django.db.models import Count, Q

from .models import Book, Loan


def books_with_authors_naive():
    """Naive version: iterating this result and reading book.authors.all()
    issues one extra SQL query for each book (N+1).
    """
    return [(book, list(book.authors.all())) for book in Book.objects.all()]


def books_with_authors_optimized():
    """Prefetch authors in one additional batched query instead of N queries."""
    books = Book.objects.prefetch_related("authors")
    return [(book, list(book.authors.all())) for book in books]


def loans_with_related_objects_optimized():
    """Load each loan's reader and book in the same query; preload book authors."""
    return Loan.objects.select_related("reader", "book").prefetch_related("book__authors")


def catalogue_with_stock_counts():
    """Annotate active loan count so the available stock is calculated in SQL."""
    return Book.objects.annotate(
        active_loans_count=Count("loans", filter=Q(loans__returned_at__isnull=True), distinct=True)
    )
