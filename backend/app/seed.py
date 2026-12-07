from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.config import ADMIN_EMAIL, ADMIN_PASSWORD
from backend.app.models import Book, User
from backend.app.security import hash_password


STARTER_BOOKS = [
    ("Don Quijote de la Mancha", "Miguel de Cervantes", "9788420412146", 1605),
    ("Orgullo y prejuicio", "Jane Austen", "9780141439518", 1813),
    ("Frankenstein", "Mary Shelley", "9780141439471", 1818),
    ("Cien años de soledad", "Gabriel García Márquez", "9780307474728", 1967),
    ("Pedro Páramo", "Juan Rulfo", "9786073126107", 1955),
    ("La casa de los espíritus", "Isabel Allende", "9780553383805", 1982),
    ("El principito", "Antoine de Saint-Exupéry", "9780156012195", 1943),
    ("1984", "George Orwell", "9780451524935", 1949),
    ("Fahrenheit 451", "Ray Bradbury", "9781451673319", 1953),
    ("Crónica de una muerte anunciada", "Gabriel García Márquez", "9781400034710", 1981),
    ("Mujeres, raza y clase", "Angela Davis", "9781608466773", 1981),
    ("El llano en llamas", "Juan Rulfo", "9786073126114", 1953),
    ("La Odisea", "Homero", "9780140268867", -700),
    ("Hamlet", "William Shakespeare", "9780743477123", 1603),
    ("Ensayo sobre la ceguera", "José Saramago", "9780156007757", 1995),
    ("Rayuela", "Julio Cortázar", "9788437604572", 1963),
    ("El amor en los tiempos del cólera", "Gabriel García Márquez", "9780307389732", 1985),
    ("Siddhartha", "Hermann Hesse", "9780553208849", 1922),
    ("La metamorfosis", "Franz Kafka", "9780553213690", 1915),
    ("El diario de Ana Frank", "Anne Frank", "9780553296983", 1947),
]


def seed_database(db: Session) -> None:
    if not db.scalar(select(Book.id).limit(1)):
        db.add_all(
            [
                Book(
                    title=title,
                    author=author,
                    isbn=isbn,
                    published_year=year,
                    copies_total=2,
                    copies_available=2,
                )
                for title, author, isbn, year in STARTER_BOOKS
            ]
        )

    if ADMIN_EMAIL and ADMIN_PASSWORD and not db.scalar(
        select(User.id).where(User.email == ADMIN_EMAIL)
    ):
        db.add(
            User(
                name="Administración",
                email=ADMIN_EMAIL,
                password_hash=hash_password(ADMIN_PASSWORD),
                role="admin",
            )
        )
    db.commit()
