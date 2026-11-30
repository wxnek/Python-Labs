"""JSON REST API routes."""

from flask import Blueprint, jsonify, request, url_for

from app.repositories import AuthorRepository, ReaderRepository
from app.services import AuthorService, BookService, LoanService, ReaderService
from app.routes.serializers import author_to_dict, book_to_dict, loan_to_dict, reader_to_dict

api_bp = Blueprint("api", __name__, url_prefix="/api")

books_service = BookService()
authors_service = AuthorService()
readers_service = ReaderService()
loans_service = LoanService()


def _json_data():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        from app.services import ServiceError
        raise ServiceError("Тело запроса должно быть JSON-объектом.")
    return data


@api_bp.get("")
def api_index():
    return jsonify({
        "name": "Library REST API",
        "version": "1.0",
        "resources": {
            "books": url_for("api.api_books", _external=False),
            "authors": url_for("api.api_authors", _external=False),
            "readers": url_for("api.api_readers", _external=False),
            "loans": url_for("api.api_loans", _external=False),
        },
        "book_filters": ["search", "genre", "author_id", "available_only", "sort", "page", "page_size"],
    })


@api_bp.get("/health")
def health():
    return jsonify({"status": "ok"})


@api_bp.get("/books")
def api_books():
    page = max(1, request.args.get("page", 1, type=int))
    page_size = min(100, max(1, request.args.get("page_size", 12, type=int)))
    available_only = request.args.get("available_only", "").lower() in {"1", "true", "yes"}
    items, total = books_service.list_books(
        search=request.args.get("search"),
        genre=request.args.get("genre"),
        author_id=request.args.get("author_id", type=int),
        available_only=available_only,
        sort=request.args.get("sort", "title"),
        page=page,
        page_size=page_size,
    )
    return jsonify({
        "items": [book_to_dict(book) for book in items],
        "pagination": {"page": page, "page_size": page_size, "total": total, "pages": (total + page_size - 1) // page_size},
    })


@api_bp.post("/books")
def api_create_book():
    book = books_service.create_book(_json_data())
    return jsonify({"item": book_to_dict(book)}), 201


@api_bp.get("/books/<int:book_id>")
def api_get_book(book_id):
    return jsonify({"item": book_to_dict(books_service.get_book(book_id))})


@api_bp.route("/books/<int:book_id>", methods=["PUT", "PATCH"])
def api_update_book(book_id):
    book = books_service.update_book(book_id, _json_data())
    return jsonify({"item": book_to_dict(book)})


@api_bp.delete("/books/<int:book_id>")
def api_delete_book(book_id):
    books_service.delete_book(book_id)
    return "", 204


@api_bp.get("/authors")
def api_authors():
    authors = authors_service.list_authors()
    return jsonify({"items": [author_to_dict(author) for author in authors]})


@api_bp.post("/authors")
def api_create_author():
    author = authors_service.create_author(_json_data())
    return jsonify({"item": author_to_dict(author)}), 201


@api_bp.get("/authors/<int:author_id>")
def api_get_author(author_id):
    author = authors_service.get_author(author_id)
    data = author_to_dict(author)
    data["books"] = [{"id": book.id, "title": book.title} for book in author.books]
    return jsonify({"item": data})


@api_bp.route("/authors/<int:author_id>", methods=["PUT", "PATCH"])
def api_update_author(author_id):
    author = authors_service.update_author(author_id, _json_data())
    return jsonify({"item": author_to_dict(author)})


@api_bp.delete("/authors/<int:author_id>")
def api_delete_author(author_id):
    authors_service.delete_author(author_id)
    return "", 204


@api_bp.get("/readers")
def api_readers():
    readers = readers_service.list_readers()
    return jsonify({"items": [reader_to_dict(reader) for reader in readers]})


@api_bp.post("/readers")
def api_create_reader():
    reader = readers_service.create_reader(_json_data())
    return jsonify({"item": reader_to_dict(reader)}), 201


@api_bp.get("/readers/<int:reader_id>")
def api_get_reader(reader_id):
    reader = readers_service.get_reader(reader_id)
    data = reader_to_dict(reader)
    data["loans"] = [{"id": loan.id, "book_id": loan.book_id, "book_title": loan.book.title, "returned_at": loan.returned_at.isoformat() if loan.returned_at else None} for loan in reader.loans]
    return jsonify({"item": data})


@api_bp.route("/readers/<int:reader_id>", methods=["PUT", "PATCH"])
def api_update_reader(reader_id):
    reader = readers_service.update_reader(reader_id, _json_data())
    return jsonify({"item": reader_to_dict(reader)})


@api_bp.delete("/readers/<int:reader_id>")
def api_delete_reader(reader_id):
    readers_service.delete_reader(reader_id)
    return "", 204


@api_bp.get("/loans")
def api_loans():
    active_only = request.args.get("active_only", "").lower() in {"1", "true", "yes"}
    reader_id = request.args.get("reader_id", type=int)
    loans = loans_service.list_loans(active_only=active_only, reader_id=reader_id)
    return jsonify({"items": [loan_to_dict(loan) for loan in loans]})


@api_bp.post("/loans")
def api_create_loan():
    data = _json_data()
    loan = loans_service.issue_book(data.get("book_id"), data.get("reader_id"), data.get("due_date"))
    return jsonify({"item": loan_to_dict(loan)}), 201


@api_bp.get("/loans/<int:loan_id>")
def api_get_loan(loan_id):
    return jsonify({"item": loan_to_dict(loans_service.get_loan(loan_id))})


@api_bp.post("/loans/<int:loan_id>/return")
def api_return_loan(loan_id):
    loan = loans_service.return_book(loan_id)
    return jsonify({"item": loan_to_dict(loan)})


@api_bp.delete("/loans/<int:loan_id>")
def api_delete_loan(loan_id):
    loans_service.delete_loan(loan_id)
    return "", 204
