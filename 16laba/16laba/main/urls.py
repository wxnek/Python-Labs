from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("accounts/signup/", views.signup, name="signup"),
    path("books/", views.book_list, name="book_list"),
    path("books/add/", views.book_create, name="book_create"),
    path("books/<int:pk>/", views.book_detail, name="book_detail"),
    path("books/<int:pk>/edit/", views.book_update, name="book_update"),
    path("books/<int:pk>/delete/", views.book_delete, name="book_delete"),
    path("books/<int:pk>/borrow/", views.issue_book, name="issue_book"),
    path("authors/", views.AuthorListView.as_view(), name="author_list"),
    path("authors/add/", views.AuthorCreateView.as_view(), name="author_create"),
    path("authors/<int:pk>/", views.AuthorDetailView.as_view(), name="author_detail"),
    path("authors/<int:pk>/edit/", views.AuthorUpdateView.as_view(), name="author_update"),
    path("authors/<int:pk>/delete/", views.AuthorDeleteView.as_view(), name="author_delete"),
    path("readers/", views.reader_list, name="reader_list"),
    path("loans/", views.loan_list, name="loan_list"),
    path("loans/overdue/", views.overdue_list, name="overdue_list"),
    path("loans/<int:pk>/return/", views.return_loan, name="return_loan"),
    path("statistics/", views.statistics, name="statistics"),
]
