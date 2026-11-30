"""Business operations for issuing and returning books."""
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import Book, Loan, Reader


class BookUnavailableError(Exception):
    """Raised when all physical copies of a book are currently on loan."""


class DuplicateActiveLoanError(Exception):
    """Raised when a reader already has this book and has not returned it."""


class AlreadyReturnedError(Exception):
    """Raised when a return operation is repeated."""


@transaction.atomic
def issue_book(reader: Reader, book_id: int, due_date=None, issued_by=None) -> Loan:
    """Create a loan atomically after checking stock and duplicate active loans."""
    book = Book.objects.select_for_update().get(pk=book_id, is_active=True)
    if Loan.objects.filter(reader=reader, book=book, returned_at__isnull=True).exists():
        raise DuplicateActiveLoanError("У читателя уже есть невозвращённый экземпляр этой книги.")

    active_count = Loan.objects.filter(book=book, returned_at__isnull=True).count()
    if active_count >= book.copies_total:
        raise BookUnavailableError("Свободных экземпляров этой книги сейчас нет.")

    today = timezone.localdate()
    due_date = due_date or today + timedelta(days=14)
    if due_date <= today:
        raise ValueError("Дата возврата должна быть позже сегодняшнего дня.")

    try:
        # A nested atomic block creates a savepoint, so a uniqueness race can be
        # translated into a domain error without breaking the outer transaction.
        with transaction.atomic():
            return Loan.objects.create(
                reader=reader,
                book=book,
                issued_by=issued_by,
                issued_at=today,
                due_date=due_date,
            )
    except IntegrityError as exc:
        if Loan.objects.filter(reader=reader, book=book, returned_at__isnull=True).exists():
            raise DuplicateActiveLoanError("У читателя уже есть невозвращённый экземпляр этой книги.") from exc
        raise


@transaction.atomic
def return_book(loan_id: int, reader: Reader | None = None) -> Loan:
    """Return a loan; an optional reader limits the operation to that reader."""
    loan = Loan.objects.select_for_update().select_related("book", "reader").get(pk=loan_id)
    if reader is not None and loan.reader_id != reader.pk:
        raise PermissionError("Нельзя вернуть выдачу другого читателя.")
    if loan.returned_at is not None:
        raise AlreadyReturnedError("Эта книга уже возвращена.")
    loan.returned_at = timezone.localdate()
    loan.save(update_fields=("returned_at",))
    return loan
