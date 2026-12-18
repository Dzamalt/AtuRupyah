"""Fill the database with a demo account and realistic sample data.

    python seed.py

Log in with demo@aturupyah.local / demo1234. Only the demo account's data is
replaced; other users are left alone.
"""
import random
from datetime import date, timedelta

from app import app
from extensions import db
from models import Inventory, Product, Sale, User

DEMO_EMAIL = "demo@aturupyah.local"
DEMO_PASSWORD = "demo1234"

# name, category, price (IDR), typical units per day
PRODUCTS = [
    ("Beras Premium 5kg", "Sembako", 78000, 6),
    ("Minyak Goreng 2L", "Sembako", 36000, 8),
    ("Gula Pasir 1kg", "Sembako", 17500, 7),
    ("Telur Ayam 1kg", "Sembako", 29000, 10),
    ("Kopi Bubuk 200g", "Minuman", 24000, 4),
    ("Teh Celup isi 25", "Minuman", 9500, 5),
    ("Air Mineral 600ml", "Minuman", 3500, 30),
    ("Mie Instan Goreng", "Makanan", 3100, 40),
    ("Sabun Mandi", "Kebersihan", 4500, 6),
    ("Deterjen 800g", "Kebersihan", 21000, 3),
    ("Pasta Gigi 190g", "Kebersihan", 13000, 2),
    ("Tisu Wajah", "Kebersihan", 11000, 2),
]

WEEKDAY_FACTOR = [0.9, 0.85, 0.9, 0.95, 1.1, 1.4, 1.3]  # Mon..Sun


def seed_database(days: int = 60):
    with app.app_context():
        user = User.query.filter_by(email=DEMO_EMAIL).first()
        if user is None:
            user = User(username="demo", email=DEMO_EMAIL)
            user.set_password(DEMO_PASSWORD)
            db.session.add(user)
            db.session.commit()

        for product in Product.query.filter_by(user_id=user.id).all():
            db.session.delete(product)
        db.session.commit()

        today = date.today()
        for name, category, price, per_day in PRODUCTS:
            product = Product(user_id=user.id, name=name, category=category, price=price)
            product.inventory = Inventory(
                quantity=random.randint(per_day * 2, per_day * 25),
                reorder_level=per_day * 3,
            )
            db.session.add(product)
            db.session.flush()
            trend = random.uniform(-0.3, 0.4)
            for offset in range(days, 0, -1):
                day = today - timedelta(days=offset)
                growth = 1 + trend * (days - offset) / days
                expected = per_day * WEEKDAY_FACTOR[day.weekday()] * growth
                qty = max(0, round(random.gauss(expected, expected * 0.3)))
                if qty:
                    db.session.add(Sale(
                        product_id=product.id, quantity_sold=qty,
                        sale_date=day, price_at_sale=price,
                    ))
        db.session.commit()
        print(f"Seeded {len(PRODUCTS)} products with {days} days of sales.")
        print(f"Log in with {DEMO_EMAIL} / {DEMO_PASSWORD}")


if __name__ == "__main__":
    seed_database()
