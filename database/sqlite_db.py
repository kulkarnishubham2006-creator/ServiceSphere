"""
ServiceSphere - SQLite Fallback Database Module
Provides an automatic local database engine when MySQL is not running or unreachable on localhost.
Supports the exact same DictCursor interface and SQL query syntax as PyMySQL.
"""

import os
import sqlite3
from werkzeug.security import generate_password_hash

DB_PATH = os.getenv("SQLITE_PATH") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "local_service_finder.db"
)

class SQLiteDictCursor:
    def __init__(self, cursor):
        self._cursor = cursor
        self.lastrowid = None

    def execute(self, query, params=None):
        # Convert %s query placeholders to ? for SQLite
        sql = query.replace("%s", "?")
        if params is None:
            res = self._cursor.execute(sql)
        else:
            res = self._cursor.execute(sql, tuple(params))
        self.lastrowid = self._cursor.lastrowid
        return res

    def executemany(self, query, seq_of_params):
        sql = query.replace("%s", "?")
        res = self._cursor.executemany(sql, seq_of_params)
        self.lastrowid = self._cursor.lastrowid
        return res

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is None:
            return None
        return dict(row)

    def fetchall(self):
        rows = self._cursor.fetchall()
        return [dict(r) for r in rows]

    def close(self):
        pass


class SQLiteConnectionWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return SQLiteDictCursor(self._conn.cursor())

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


def init_sqlite_db():
    """Initializes tables and seeds default test data if database is empty."""
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        phone TEXT,
        role TEXT NOT NULL DEFAULT 'customer',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS providers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL DEFAULT 'General Service',
        description TEXT,
        experience_years INTEGER DEFAULT 0,
        address TEXT,
        latitude REAL DEFAULT 0.0,
        longitude REAL DEFAULT 0.0,
        availability TEXT DEFAULT 'Available',
        verified INTEGER DEFAULT 0,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        provider_id INTEGER NOT NULL,
        service_date TEXT NOT NULL,
        message TEXT,
        service_address TEXT,
        service_latitude REAL,
        service_longitude REAL,
        status TEXT DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (provider_id) REFERENCES providers(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS reviews (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        provider_id INTEGER NOT NULL,
        rating INTEGER NOT NULL,
        comment TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (provider_id) REFERENCES providers(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS notifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        message TEXT NOT NULL,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS customer_locations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL UNIQUE,
        address TEXT,
        latitude REAL,
        longitude REAL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS review_analysis (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        review_id INTEGER NOT NULL UNIQUE,
        sentiment TEXT DEFAULT 'Neutral',
        sentiment_score INTEGER DEFAULT 50,
        summary TEXT,
        aspect_data TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (review_id) REFERENCES reviews(id) ON DELETE CASCADE
    )
    """)

    conn.commit()

    # Auto-repair legacy corrupted or truncated password hashes
    pw_hash = generate_password_hash("password123")
    cur.execute("UPDATE users SET password = ? WHERE password = 'scrypt:32768:8:1' OR length(password) < 30", (pw_hash,))
    conn.commit()

    # Seed data if users table is empty
    cur.execute("SELECT COUNT(*) FROM users")
    if cur.fetchone()[0] == 0:
        users = [
            (1, 'System Administrator', 'admin@localfinder.com', pw_hash, '+91 9876543210', 'admin'),
            (2, 'Rahul Sharma', 'rahul@electrics.com', pw_hash, '+91 9822011223', 'provider'),
            (3, 'Shree Patil', 'shree@plumbing.com', pw_hash, '+91 9822033445', 'provider'),
            (4, 'Priya Kulkarni', 'priya@cleanhome.com', pw_hash, '+91 9822055667', 'provider'),
            (5, 'Amit Verma', 'amit@cooltech.com', pw_hash, '+91 9822077889', 'provider'),
            (6, 'Omkar Sutar', 'omkar@carpentry.com', pw_hash, '+91 9822099001', 'provider'),
            (7, 'Vikram Shinde', 'vikram@mechanics.com', pw_hash, '+91 9822111222', 'provider'),
            (8, 'Rajesh Deshmukh', 'customer1@example.com', pw_hash, '+91 9988776655', 'customer'),
            (9, 'Sneha Joshi', 'customer2@example.com', pw_hash, '+91 9988665544', 'customer'),
            (10, 'Sanjay Jadhav', 'sanjay@painter.com', pw_hash, '+91 9822334455', 'provider')
        ]
        cur.executemany("INSERT INTO users (id, name, email, password, phone, role) VALUES (?, ?, ?, ?, ?, ?)", users)

        providers = [
            (1, 2, 'Electrician', 'Expert domestic and industrial electrical wiring, MCB replacements, LED setups, short-circuit diagnostics, and appliance fitting.', 8, 'Station Road, Miraj', 16.8222, 74.6468, 'Available', 1),
            (2, 3, 'Plumber', 'Specialists in pipe leak repairs, sanitary installations, water tank cleaning, pump fitting, and bathroom fittings.', 10, 'Vishrambag, Sangli', 16.8524, 74.5815, 'Available', 1),
            (3, 4, 'Home Cleaning', 'Deep home cleaning, sofa & carpet shampooing, kitchen degreasing, and post-renovation cleaning services.', 5, 'Rajarampuri, Kolhapur', 16.6913, 74.2449, 'Available', 1),
            (4, 5, 'AC Repair', 'Prompt AC servicing, gas refilling, copper piping, installation, and inverter board repair for all major brands.', 6, 'Kupwad Road, Miraj', 16.8300, 74.6300, 'Available', 1),
            (5, 6, 'Carpenter', 'Custom wooden furniture crafting, modular kitchen setup, door lock fitting, hinge repair, and wardrobe modifications.', 12, 'Kothrud, Pune', 18.5074, 73.8077, 'Available', 1),
            (6, 7, 'Mechanic', 'Doorstep two-wheeler and four-wheeler breakdown assistance, oil change, battery jumpstart, and brake tuning.', 7, 'Gaon Bhag, Sangli', 16.8600, 74.5600, 'Available', 1),
            (7, 10, 'Painter', 'Interior wall painting, texture finish, waterproof coating, exterior house painting, and putty application.', 9, 'Baner, Pune', 18.5590, 73.7868, 'Available', 0)
        ]
        cur.executemany("INSERT INTO providers (id, user_id, category, description, experience_years, address, latitude, longitude, availability, verified) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", providers)

        bookings = [
            (1, 8, 1, '2026-10-12', 'Need urgent replacement of main DB switchboard and bedroom light installation.', 'Accepted'),
            (2, 8, 2, '2026-10-09', 'Water pipe leakage under kitchen sink needing urgent repair.', 'Completed'),
            (3, 9, 3, '2026-10-14', 'Full 3BHK deep cleaning request before upcoming family function.', 'Pending'),
            (4, 9, 4, '2026-10-06', 'Split AC cooling issue and filter cleaning service required.', 'Completed'),
            (5, 8, 5, '2026-10-13', 'Main wooden door lock alignment and cabinet door repair.', 'In Progress')
        ]
        cur.executemany("INSERT INTO bookings (id, customer_id, provider_id, service_date, message, status) VALUES (?, ?, ?, ?, ?, ?)", bookings)

        reviews = [
            (1, 8, 2, 5, 'Shree Plumbing arrived promptly and resolved the kitchen leak in under an hour. Very clean and professional work!'),
            (2, 9, 4, 5, 'CoolTech AC service was excellent. Honest pricing, thorough gas refill, and cooling works like brand new.'),
            (3, 8, 1, 5, 'Rahul is an exceptionally skilled electrician. Quick diagnosis and safe installation.'),
            (4, 9, 3, 4, 'Very thorough cleaning process! Left our home spotless.')
        ]
        cur.executemany("INSERT INTO reviews (id, customer_id, provider_id, rating, comment) VALUES (?, ?, ?, ?, ?)", reviews)

        notifs = [
            (1, 8, 'Your booking request with Shree Plumbing Solutions has been completed.', 0),
            (2, 2, 'New booking request received from Rajesh Deshmukh for tomorrow.', 0),
            (3, 8, 'Your booking request with Rahul Electric Services was ACCEPTED.', 1)
        ]
        cur.executemany("INSERT INTO notifications (id, user_id, message, is_read) VALUES (?, ?, ?, ?)", notifs)

        conn.commit()

    conn.close()


def get_sqlite_cursor():
    """Returns (conn_wrapper, cursor) backed by the local SQLite database."""
    init_sqlite_db()
    raw_conn = sqlite3.connect(DB_PATH, timeout=10)
    raw_conn.row_factory = sqlite3.Row
    wrapper = SQLiteConnectionWrapper(raw_conn)
    return wrapper, wrapper.cursor()
