"""Server-rendered HTML routes."""

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.services import (
    AuthorService,
    BookService,
    LibraryDashboardService,
    LoanService,
    ReaderService,
    ServiceError,
)

web_bp = Blueprint("web", __name__)
books_service = BookService()
authors_service = AuthorService()
readers_service = ReaderService()
loans_service = LoanService()
dashboard_service = LibraryDashboardService()


def _page_number():
    try:
        return max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        return 1


def _form_data():
    data = request.form.to_dict()
    if "author_ids" in request.form:
        data["author_ids"] = request.form.getlist("author_ids")
    return data


@web_bp.get("/")
def index():
    return render_template("index.html", summary=dashboard_service.get_summary())


@web_bp.get("/books")
def book_list():
    page = _page_number()
    page_size = 12
    filters = {
        "search": request.args.get("search", "").strip() or None,
        "genre": request.args.get("genre") or None,
        "author_id": request.args.get("author_id", type=int),
        "available_only": request.args.get("available_only") == "1",
        "sort": request.args.get("sort", "title"),
        "page": page,
        "page_size": page_size,
    }
    books, total = books_service.list_books(**filters)
    return render_template(
        "books/list.html",
        books=books,
        authors=authors_service.list_authors(),
        genres=books_service.books.genres(),
        filters=filters,
        total=total,
        pages=max(1, (total + page_size - 1) // page_size),
    )


@web_bp.get("/books/new")
def book_create_form():
    return render_template("books/form.html", book=None, authors=authors_service.list_authors(), selected_authors=[])


@web_bp.post("/books/new")
def book_create():
    try:
        book = books_service.create_book(_form_data())
        flash(f"Книга «{book.title}» добавлена в каталог.", "success")
        return redirect(url_for("web.book_detail", book_id=book.id))
    except ServiceError as exc:
        flash(exc.message, "error")
        return render_template("books/form.html", book=None, authors=authors_service.list_authors(), selected_authors=request.form.getlist("author_ids")), exc.status_code


@web_bp.get("/books/<int:book_id>")
def book_detail(book_id):
    book = books_service.get_book(book_id)
    return render_template("books/detail.html", book=book)


@web_bp.get("/books/<int:book_id>/edit")
def book_edit_form(book_id):
    book = books_service.get_book(book_id)
    return render_template("books/form.html", book=book, authors=authors_service.list_authors(), selected_authors=[str(author.id) for author in book.authors])


@web_bp.post("/books/<int:book_id>/edit")
def book_edit(book_id):
    try:
        book = books_service.update_book(book_id, _form_data())
        flash("Данные книги обновлены.", "success")
        return redirect(url_for("web.book_detail", book_id=book.id))
    except ServiceError as exc:
        flash(exc.message, "error")
        book = books_service.get_book(book_id)
        return render_template("books/form.html", book=book, authors=authors_service.list_authors(), selected_authors=request.form.getlist("author_ids")), exc.status_code


@web_bp.post("/books/<int:book_id>/delete")
def book_delete(book_id):
    try:
        books_service.delete_book(book_id)
        flash("Книга удалена из каталога.", "success")
    except ServiceError as exc:
        flash(exc.message, "error")
    return redirect(url_for("web.book_list"))


@web_bp.get("/authors")
def author_list():
    return render_template("authors/list.html", authors=authors_service.list_authors())


@web_bp.get("/authors/new")
def author_create_form():
    return render_template("authors/form.html", author=None)


@web_bp.post("/authors/new")
def author_create():
    try:
        author = authors_service.create_author(_form_data())
        flash("Автор добавлен.", "success")
        return redirect(url_for("web.author_list"))
    except ServiceError as exc:
        flash(exc.message, "error")
        return render_template("authors/form.html", author=None), exc.status_code


@web_bp.get("/authors/<int:author_id>")
def author_detail(author_id):
    return render_template("authors/detail.html", author=authors_service.get_author(author_id))


@web_bp.get("/authors/<int:author_id>/edit")
def author_edit_form(author_id):
    return render_template("authors/form.html", author=authors_service.get_author(author_id))


@web_bp.post("/authors/<int:author_id>/edit")
def author_edit(author_id):
    try:
        authors_service.update_author(author_id, _form_data())
        flash("Данные автора обновлены.", "success")
        return redirect(url_for("web.author_detail", author_id=author_id))
    except ServiceError as exc:
        flash(exc.message, "error")
        return render_template("authors/form.html", author=authors_service.get_author(author_id)), exc.status_code


@web_bp.post("/authors/<int:author_id>/delete")
def author_delete(author_id):
    try:
        authors_service.delete_author(author_id)
        flash("Автор удалён.", "success")
    except ServiceError as exc:
        flash(exc.message, "error")
    return redirect(url_for("web.author_list"))


@web_bp.get("/readers")
def reader_list():
    return render_template("readers/list.html", readers=readers_service.list_readers())


@web_bp.get("/readers/new")
def reader_create_form():
    return render_template("readers/form.html", reader=None)


@web_bp.post("/readers/new")
def reader_create():
    try:
        reader = readers_service.create_reader(_form_data())
        flash("Читатель зарегистрирован.", "success")
        return redirect(url_for("web.reader_detail", reader_id=reader.id))
    except ServiceError as exc:
        flash(exc.message, "error")
        return render_template("readers/form.html", reader=None), exc.status_code


@web_bp.get("/readers/<int:reader_id>")
def reader_detail(reader_id):
    reader = readers_service.get_reader(reader_id)
    return render_template("readers/detail.html", reader=reader)


@web_bp.get("/readers/<int:reader_id>/edit")
def reader_edit_form(reader_id):
    return render_template("readers/form.html", reader=readers_service.get_reader(reader_id))


@web_bp.post("/readers/<int:reader_id>/edit")
def reader_edit(reader_id):
    try:
        readers_service.update_reader(reader_id, _form_data())
        flash("Данные читателя обновлены.", "success")
        return redirect(url_for("web.reader_detail", reader_id=reader_id))
    except ServiceError as exc:
        flash(exc.message, "error")
        return render_template("readers/form.html", reader=readers_service.get_reader(reader_id)), exc.status_code


@web_bp.post("/readers/<int:reader_id>/delete")
def reader_delete(reader_id):
    try:
        readers_service.delete_reader(reader_id)
        flash("Читатель удалён.", "success")
    except ServiceError as exc:
        flash(exc.message, "error")
    return redirect(url_for("web.reader_list"))


@web_bp.get("/loans")
def loan_list():
    active_only = request.args.get("status") == "active"
    reader_id = request.args.get("reader_id", type=int)
    return render_template("loans/list.html", loans=loans_service.list_loans(active_only=active_only, reader_id=reader_id), active_only=active_only)


@web_bp.get("/loans/new")
def loan_create_form():
    from app.repositories import BookRepository, ReaderRepository
    available_books, _ = BookRepository().list(available_only=True, sort="title", page=1, page_size=500)
    return render_template("loans/form.html", books=available_books, readers=ReaderRepository().list())


@web_bp.post("/loans/new")
def loan_create():
    try:
        loan = loans_service.issue_book(request.form.get("book_id"), request.form.get("reader_id"), request.form.get("due_date") or None)
        flash(f"Книга «{loan.book.title}» выдана читателю {loan.reader.full_name}.", "success")
        return redirect(url_for("web.loan_list"))
    except ServiceError as exc:
        flash(exc.message, "error")
        return redirect(url_for("web.loan_create_form"))


@web_bp.post("/loans/<int:loan_id>/return")
def loan_return(loan_id):
    try:
        loans_service.return_book(loan_id)
        flash("Возврат книги зарегистрирован.", "success")
    except ServiceError as exc:
        flash(exc.message, "error")
    return redirect(request.referrer or url_for("web.loan_list"))


@web_bp.post("/loans/<int:loan_id>/delete")
def loan_delete(loan_id):
    try:
        loans_service.delete_loan(loan_id)
        flash("Запись о выдаче удалена.", "success")
    except ServiceError as exc:
        flash(exc.message, "error")
    return redirect(url_for("web.loan_list"))
