import hmac
import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from backend.app.config import LATE_FEE_PER_DAY, MAX_ACTIVE_LOANS
from backend.app.database import get_db
from backend.app.logic import MAX_LOAN_DAYS, calculate_due_date, calculate_late_fee
from backend.app.models import Book, ExtensionRequest, Loan, User
from backend.app.security import hash_password, verify_password
from backend.app.web import templates


async def validate_csrf(request: Request) -> None:
    if request.method != "POST":
        return
    form = await request.form()
    expected = request.session.get("csrf_token", "")
    supplied = str(form.get("_csrf", ""))
    if not expected or not hmac.compare_digest(expected, supplied):
        raise HTTPException(status_code=403, detail="Invalid or missing CSRF token")


router = APIRouter(dependencies=[Depends(validate_csrf)])


def redirect(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=303)


def current_user(request: Request, db: Session) -> User | None:
    user_id = request.session.get("user_id")
    if not user_id:
        return None
    return db.get(User, user_id)


def page(request: Request, db: Session, name: str, **context: object) -> HTMLResponse:
    if "csrf_token" not in request.session:
        request.session["csrf_token"] = secrets.token_urlsafe(32)
    return templates.TemplateResponse(
        request=request,
        name=name,
        context={
            "user": current_user(request, db),
            "notice": request.query_params.get("notice"),
            "csrf_token": request.session["csrf_token"],
            "today": date.today(),
            **context,
        },
    )


def require_user(request: Request, db: Session) -> User | RedirectResponse:
    user = current_user(request, db)
    return user if user else redirect("/login?notice=Inicia%20sesion%20para%20continuar")


def require_admin(request: Request, db: Session) -> User | RedirectResponse:
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    return user if user.role == "admin" else redirect("/?notice=Acceso%20solo%20para%20administracion")


@router.get("/", response_class=HTMLResponse)
def home(request: Request, db: Session = Depends(get_db)):
    user = current_user(request, db)
    active_loans = []
    debt = Decimal("0.00")
    if user:
        active_loans = db.scalars(
            select(Loan)
            .options(joinedload(Loan.book))
            .where(Loan.user_id == user.id, Loan.returned_on.is_(None))
            .order_by(Loan.due_date)
        ).all()
        debt = sum(
            (
                loan.late_fee
                + (
                    calculate_late_fee(loan.due_date, date.today(), LATE_FEE_PER_DAY)
                    if loan.returned_on is None
                    else Decimal("0")
                )
                for loan in db.scalars(
                    select(Loan).where(Loan.user_id == user.id)
                ).all()
            ),
            Decimal("0.00"),
        )
    return page(
        request,
        db,
        "home.html",
        active_loans=active_loans,
        max_active_loans=MAX_ACTIVE_LOANS,
        debt=debt,
    )


@router.get("/books", response_class=HTMLResponse)
def books(
    request: Request,
    q: str = "",
    mode: str = "manual",
    db: Session = Depends(get_db),
):
    statement = select(Book).order_by(Book.title)
    term = q.strip()
    if term:
        pattern = f"%{term}%"
        if mode == "title":
            statement = statement.where(Book.title.ilike(pattern))
        elif mode == "isbn":
            statement = statement.where(Book.isbn.ilike(pattern))
        else:
            statement = statement.where(
                or_(
                    Book.title.ilike(pattern),
                    Book.author.ilike(pattern),
                    Book.isbn.ilike(pattern),
                    Book.description.ilike(pattern),
                )
            )
    return page(request, db, "books.html", books=db.scalars(statement).all(), q=q, mode=mode)


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request, db: Session = Depends(get_db)):
    return page(request, db, "auth.html", action="/register", title="Crear cuenta", is_register=True)


@router.post("/register")
def register(
    request: Request,
    name: str = Form(min_length=2, max_length=120),
    email: str = Form(max_length=255),
    password: str = Form(min_length=8, max_length=128),
    db: Session = Depends(get_db),
):
    email = email.strip().lower()
    if db.scalar(select(User.id).where(User.email == email)):
        return page(
            request, db, "auth.html", action="/register", title="Crear cuenta",
            is_register=True, error="Ese correo ya tiene una cuenta.",
        )
    db.add(User(name=name.strip(), email=email, password_hash=hash_password(password)))
    db.commit()
    return redirect("/login?notice=Cuenta%20creada.%20Inicia%20sesion")


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request, db: Session = Depends(get_db)):
    return page(request, db, "auth.html", action="/login", title="Iniciar sesión", is_register=False)


@router.post("/login")
def login(
    request: Request,
    email: str = Form(),
    password: str = Form(),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not user or not verify_password(password, user.password_hash):
        return page(
            request, db, "auth.html", action="/login", title="Iniciar sesión",
            is_register=False, error="Correo o contraseña incorrectos.",
        )
    request.session.clear()
    request.session["user_id"] = user.id
    return redirect("/")


@router.post("/logout")
def logout(request: Request):
    request.session.clear()
    return redirect("/")


@router.post("/admin/books")
def create_book(
    request: Request,
    title: str = Form(min_length=1, max_length=240),
    author: str = Form(min_length=1, max_length=180),
    isbn: str = Form(min_length=10, max_length=20),
    published_year: int = Form(ge=-1000, le=2100),
    copies_total: int = Form(ge=1, le=1000),
    description: str = Form(default="", max_length=4000),
    db: Session = Depends(get_db),
):
    admin = require_admin(request, db)
    if isinstance(admin, RedirectResponse):
        return admin
    if db.scalar(select(Book.id).where(Book.isbn == isbn.strip())):
        return redirect("/books?notice=Ya%20existe%20un%20libro%20con%20ese%20ISBN")
    db.add(
        Book(
            title=title.strip(),
            author=author.strip(),
            isbn=isbn.strip(),
            published_year=published_year,
            copies_total=copies_total,
            copies_available=copies_total,
            description=description.strip(),
        )
    )
    db.commit()
    return redirect("/books?notice=Libro%20registrado")


@router.post("/admin/books/{book_id}/delete")
def delete_book(book_id: int, request: Request, db: Session = Depends(get_db)):
    admin = require_admin(request, db)
    if isinstance(admin, RedirectResponse):
        return admin
    book = db.get(Book, book_id)
    if not book:
        return redirect("/books?notice=No%20se%20encontro%20el%20libro")
    if db.scalar(select(Loan.id).where(Loan.book_id == book.id)):
        return redirect("/books?notice=No%20se%20puede%20eliminar%20un%20libro%20con%20historial")
    db.delete(book)
    db.commit()
    return redirect("/books?notice=Libro%20eliminado")


@router.post("/admin/books/{book_id}/edit")
def update_book(
    book_id: int,
    request: Request,
    title: str = Form(min_length=1, max_length=240),
    author: str = Form(min_length=1, max_length=180),
    isbn: str = Form(min_length=10, max_length=20),
    published_year: int = Form(ge=-1000, le=2100),
    copies_total: int = Form(ge=1, le=1000),
    description: str = Form(default="", max_length=4000),
    db: Session = Depends(get_db),
):
    admin = require_admin(request, db)
    if isinstance(admin, RedirectResponse):
        return admin
    book = db.get(Book, book_id)
    if not book:
        return redirect("/books?notice=No%20se%20encontro%20el%20libro")
    duplicate = db.scalar(
        select(Book.id).where(Book.isbn == isbn.strip(), Book.id != book.id)
    )
    checked_out = book.copies_total - book.copies_available
    if duplicate:
        return redirect("/books?notice=Ya%20existe%20un%20libro%20con%20ese%20ISBN")
    if copies_total < checked_out:
        return redirect("/books?notice=El%20total%20no%20puede%20ser%20menor%20a%20los%20ejemplares%20prestados")
    book.title = title.strip()
    book.author = author.strip()
    book.isbn = isbn.strip()
    book.published_year = published_year
    book.copies_total = copies_total
    book.copies_available = copies_total - checked_out
    book.description = description.strip()
    db.commit()
    return redirect("/books?notice=Libro%20actualizado")


@router.post("/loans/{book_id}")
def borrow_book(
    book_id: int,
    request: Request,
    days: int = Form(ge=1, le=MAX_LOAN_DAYS),
    db: Session = Depends(get_db),
):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    active_loans = db.scalars(
        select(Loan.id).where(Loan.user_id == user.id, Loan.returned_on.is_(None))
    ).all()
    if len(active_loans) >= MAX_ACTIVE_LOANS:
        return redirect("/?notice=Alcanzaste%20el%20limite%20de%20prestamos")
    book = db.get(Book, book_id)
    if not book or book.copies_available < 1:
        return redirect("/books?notice=No%20hay%20ejemplares%20disponibles")
    loan = Loan(
        user_id=user.id,
        book_id=book.id,
        borrowed_on=date.today(),
        due_date=calculate_due_date(date.today(), days),
    )
    book.copies_available -= 1
    db.add(loan)
    db.commit()
    return redirect("/?notice=Prestamo%20registrado")


@router.post("/loans/{loan_id}/return")
def return_book(loan_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    loan = db.scalar(
        select(Loan).options(joinedload(Loan.book)).where(Loan.id == loan_id)
    )
    if not loan or loan.returned_on is not None:
        return redirect("/?notice=Prestamo%20no%20disponible")
    if user.role != "admin" and loan.user_id != user.id:
        return redirect("/?notice=No%20tienes%20permiso%20para%20devolver%20este%20libro")
    loan.returned_on = date.today()
    loan.late_fee = calculate_late_fee(loan.due_date, date.today(), LATE_FEE_PER_DAY)
    loan.book.copies_available += 1
    db.commit()
    return redirect("/?notice=Devolucion%20registrada")


@router.post("/loans/{loan_id}/extensions")
def request_extension(
    loan_id: int,
    request: Request,
    message: str = Form(min_length=5, max_length=2000),
    requested_days: int = Form(ge=1, le=MAX_LOAN_DAYS),
    db: Session = Depends(get_db),
):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    loan = db.get(Loan, loan_id)
    if not loan or loan.user_id != user.id or loan.returned_on:
        return redirect("/?notice=Prestamo%20no%20disponible")
    pending = db.scalar(
        select(ExtensionRequest.id).where(
            ExtensionRequest.loan_id == loan.id,
            ExtensionRequest.status == "pending",
        )
    )
    if pending:
        return redirect("/?notice=Ya%20hay%20una%20solicitud%20pendiente")
    db.add(
        ExtensionRequest(
            loan_id=loan.id,
            user_id=user.id,
            message=message.strip(),
            requested_days=requested_days,
        )
    )
    db.commit()
    return redirect("/?notice=Solicitud%20enviada%20a%20administracion")


@router.get("/admin", response_class=HTMLResponse)
def admin_dashboard(request: Request, db: Session = Depends(get_db)):
    admin = require_admin(request, db)
    if isinstance(admin, RedirectResponse):
        return admin
    requests = db.scalars(
        select(ExtensionRequest)
        .options(joinedload(ExtensionRequest.user), joinedload(ExtensionRequest.loan).joinedload(Loan.book))
        .order_by(ExtensionRequest.created_at.desc())
    ).all()
    users = db.scalars(select(User).order_by(User.name)).all()
    all_loans = db.scalars(select(Loan)).all()
    loans = db.scalars(
        select(Loan).options(joinedload(Loan.user), joinedload(Loan.book))
        .order_by(Loan.borrowed_on.desc()).limit(100)
    ).all()
    user_debts = {account.id: Decimal("0.00") for account in users}
    loan_fees = {}
    for loan in all_loans:
        user_debts[loan.user_id] += loan.late_fee
        loan_fees[loan.id] = loan.late_fee
        if loan.returned_on is None:
            current_fee = calculate_late_fee(
                loan.due_date, date.today(), LATE_FEE_PER_DAY
            )
            user_debts[loan.user_id] += current_fee
            loan_fees[loan.id] += current_fee
    return page(
        request, db, "admin.html", requests=requests, users=users, loans=loans,
        max_active_loans=MAX_ACTIVE_LOANS, user_debts=user_debts, loan_fees=loan_fees,
    )


@router.post("/admin/extensions/{request_id}/{decision}")
def resolve_extension(
    request_id: int,
    decision: str,
    request: Request,
    reply: str = Form(default="", max_length=1000),
    db: Session = Depends(get_db),
):
    admin = require_admin(request, db)
    if isinstance(admin, RedirectResponse):
        return admin
    extension = db.get(ExtensionRequest, request_id)
    if not extension or extension.status != "pending" or decision not in {"approve", "reject"}:
        return redirect("/admin?notice=Solicitud%20no%20disponible")
    extension.admin_reply = reply.strip()
    extension.status = "approved" if decision == "approve" else "rejected"
    extension.resolved_at = datetime.utcnow()
    if decision == "approve":
        loan = db.get(Loan, extension.loan_id)
        if not loan or loan.returned_on:
            extension.status = "rejected"
            extension.admin_reply = "No se puede prorrogar un préstamo ya devuelto."
        else:
            loan.due_date += timedelta(days=extension.requested_days)
    db.commit()
    return redirect("/admin?notice=Solicitud%20resuelta")


@router.post("/admin/users/{user_id}/role")
def update_user_role(
    user_id: int,
    request: Request,
    role: str = Form(),
    db: Session = Depends(get_db),
):
    admin = require_admin(request, db)
    if isinstance(admin, RedirectResponse):
        return admin
    user = db.get(User, user_id)
    if not user or role not in {"admin", "borrower"} or user.id == admin.id:
        return redirect("/admin?notice=No%20se%20pudo%20actualizar%20el%20rol")
    user.role = role
    db.commit()
    return redirect("/admin?notice=Rol%20actualizado")

