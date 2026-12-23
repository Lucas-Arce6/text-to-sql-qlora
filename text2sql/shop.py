"""La tienda: un tostadero de café inventado que vende por internet.

Es la base de la demo y del segundo examen. Todo sale de un sorteo con semilla: la misma semilla da
siempre la misma tienda, y ningún cliente es una persona real.
"""

import random
from datetime import date, timedelta

SCHEMA = """\
CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, city TEXT, country TEXT, joined_on DATE);
CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, kind TEXT, origin TEXT, roast TEXT, \
price REAL, stock INTEGER);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER REFERENCES customers(id), \
ordered_on DATE, status TEXT);
CREATE TABLE order_items (order_id INTEGER REFERENCES orders(id), \
product_id INTEGER REFERENCES products(id), quantity INTEGER, unit_price REAL);
"""

_FIRST = [
    "Alice",
    "Ben",
    "Clara",
    "Diego",
    "Elena",
    "Felix",
    "Grace",
    "Hugo",
    "Irene",
    "Jonas",
    "Kate",
    "Liam",
    "Marta",
    "Noah",
    "Olga",
]
_LAST = [
    "Adams",
    "Byrne",
    "Costa",
    "Duarte",
    "Evans",
    "Fischer",
    "García",
    "Hughes",
    "Keller",
    "Laurent",
    "Moreau",
    "Núñez",
]
_CITIES = {
    "Lisbon": "Portugal",
    "Porto": "Portugal",
    "Madrid": "Spain",
    "Valencia": "Spain",
    "London": "United Kingdom",
    "Leeds": "United Kingdom",
    "Dublin": "Ireland",
    "Berlin": "Germany",
    "Munich": "Germany",
    "Paris": "France",
    "Lyon": "France",
    "Rosario": "Argentina",
}
# nombre, tipo, origen, tueste, precio, stock (los equipos no tienen origen ni tueste)
_PRODUCTS = [
    ("Huila Dawn", "beans", "Colombia", "light", 15.5, 120),
    ("Nariño Reserve", "beans", "Colombia", "medium", 18.0, 45),
    ("Yirgacheffe Bloom", "beans", "Ethiopia", "light", 17.25, 80),
    ("Sidamo Sun", "beans", "Ethiopia", "medium", 16.0, 0),
    ("Antigua Classic", "beans", "Guatemala", "medium", 14.75, 95),
    ("Cerrado Gold", "beans", "Brazil", "medium", 12.5, 210),
    ("Santos Nights", "beans", "Brazil", "dark", 11.75, 175),
    ("Nyeri Peak", "beans", "Kenya", "light", 19.5, 30),
    ("Midnight Espresso", "beans", "Brazil", "dark", 13.0, 260),
    ("Toraja Forest", "beans", "Indonesia", "dark", 16.75, 0),
    ("Paper Filters", "equipment", None, None, 6.5, 500),
    ("Pour-Over Kit", "equipment", None, None, 32.0, 40),
    ("Hand Grinder", "equipment", None, None, 58.0, 18),
    ("Gooseneck Kettle", "equipment", None, None, 74.0, 12),
    ("Travel Press", "equipment", None, None, 27.0, 0),
    ("Digital Scale", "equipment", None, None, 39.0, 22),
]
_CUSTOMERS, _ORDERS = 60, 400
_FIRST_DAY, _LAST_DAY = date(2025, 1, 1), date(2025, 12, 31)


def _value(value) -> str:
    """Un valor escrito como lo espera SQL."""
    if value is None:
        return "NULL"
    if isinstance(value, str | date):
        return "'" + str(value).replace("'", "''") + "'"
    return str(value)


def _insert(table: str, rows: list[tuple]) -> str:
    lines = ",\n".join("(" + ", ".join(map(_value, row)) + ")" for row in rows)
    return f"INSERT INTO {table} VALUES\n{lines};\n"


def _status(day: date) -> str:
    """Los pedidos viejos ya llegaron; los de los últimos días todavía no salieron."""
    if day > date(2025, 12, 24):
        return "pending"
    return "shipped" if day > date(2025, 12, 12) else "delivered"


def shop_script(seed: int = 0) -> str:
    """La tienda entera como texto SQL: las cuatro tablas y sus filas."""
    rng = random.Random(seed)
    names = rng.sample([f"{first} {last}" for first in _FIRST for last in _LAST], _CUSTOMERS)
    customers = []
    for number, name in enumerate(names, start=1):
        city = rng.choice(list(_CITIES))
        joined = date(2023, 1, 1) + timedelta(days=rng.randrange(900))
        customers.append((number, name, city, _CITIES[city], joined))
    products = [(number, *product) for number, product in enumerate(_PRODUCTS, start=1)]

    # Algunos clientes compran mucho y otros nada, como en cualquier negocio.
    appetite = {customer[0]: rng.choice([0, 1, 1, 2, 3, 6]) for customer in customers}
    # El café se vende todos los días; una pava, cada tanto.
    popularity = [rng.uniform(3, 9) if p[2] == "beans" else rng.uniform(1, 3) for p in products]
    days = sorted(rng.randrange((_LAST_DAY - _FIRST_DAY).days + 1) for _ in range(_ORDERS))
    orders, items = [], []
    for number, offset in enumerate(days, start=1):
        day = _FIRST_DAY + timedelta(days=offset)
        members = [c[0] for c in customers if c[4] <= day]
        buyer = rng.choices(members, [appetite[c] for c in members])[0]
        orders.append((number, buyer, day, _status(day)))
        basket = set(rng.choices(products, popularity, k=rng.randint(1, 4)))
        for product in sorted(basket):
            items.append((number, product[0], rng.randint(1, 3), product[5]))

    tables = {"customers": customers, "products": products, "orders": orders, "order_items": items}
    return SCHEMA + "".join(_insert(table, rows) for table, rows in tables.items())
