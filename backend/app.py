import os
import sys
import json
import urllib.parse
import urllib.request
from datetime import date, datetime
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
from werkzeug.security import generate_password_hash, check_password_hash

# Ensure project root and backend are on sys.path
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)
BACKEND_DIR = os.path.abspath(os.path.dirname(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from config import Config, missing_db_config_message, use_sqlite
from recommendation import recommend_providers, haversine_distance, format_distance
from services.review_ai import analyze_review, get_review_insights

# Resolve template and static folders
template_dir = os.path.join(BASE_DIR, "frontend", "templates")
static_dir = os.path.join(BASE_DIR, "frontend", "static")

if not os.path.isdir(template_dir):
    template_dir = os.path.join(BACKEND_DIR, "templates")
if not os.path.isdir(static_dir):
    static_dir = os.path.join(BACKEND_DIR, "static")

# Initialize Flask App
app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
app.config.from_object(Config)

# Jinja2 filter: safely format dates that may be strings (SQLite) or datetime objects
@app.template_filter('strftime_safe')
def strftime_safe(value, fmt='%b %d, %Y'):
    """Format a date/datetime/string safely regardless of DB backend."""
    if value is None:
        return 'N/A'
    if isinstance(value, (datetime, date)):
        return value.strftime(fmt)
    # Try parsing common string formats returned by SQLite
    for parse_fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M:%S.%f', '%Y-%m-%d'):
        try:
            return datetime.strptime(str(value)[:19], parse_fmt).strftime(fmt)
        except (ValueError, TypeError):
            continue
    return str(value)  # fallback: return as-is

# Database Connection Wrapper (supports PyMySQL & Flask-MySQLdb)
try:
    from flask_mysqldb import MySQL
    mysql = MySQL(app)
    USE_PYMYSQL = False
except ImportError:
    import pymysql
    USE_PYMYSQL = True

def get_db_cursor():
    """Returns a dict-based DB connection cursor regardless of connector library used."""
    if use_sqlite():
        from database.sqlite_db import get_sqlite_cursor
        return get_sqlite_cursor()
    if not USE_PYMYSQL:
        conn = mysql.connection
        return conn, conn.cursor()
    else:
        db_name = app.config.get("MYSQL_DATABASE") or app.config.get("MYSQL_DB", "local_service_finder")
        password = app.config.get("MYSQL_PASSWORD")
        if password is None or str(password).strip() == "":
            raise RuntimeError(
                missing_db_config_message(
                    "MYSQL_PASSWORD was empty when opening a database connection."
                )
            )
        try:
            conn = pymysql.connect(
                host=app.config.get("MYSQL_HOST", "localhost"),
                port=int(app.config.get("MYSQL_PORT", 3306)),
                user=app.config.get("MYSQL_USER", "root"),
                password=str(password),
                database=db_name,
                cursorclass=pymysql.cursors.DictCursor,
                autocommit=True
            )
        except pymysql.err.OperationalError as exc:
            code = exc.args[0] if exc.args else None
            if code == 1045:
                raise RuntimeError(
                    "MySQL rejected the username/password from .env "
                    "(error 1045). Update MYSQL_USER and MYSQL_PASSWORD "
                    "in the project .env file. The password is not stored "
                    "in source code."
                ) from exc
            if code == 1049:
                raise RuntimeError(
                    f"MySQL database {db_name!r} was not found (error 1049). "
                    "MYSQL_DATABASE should be local_service_finder unless this "
                    "install uses a different name. The app will not create or "
                    "reset the database automatically."
                ) from exc
            # MySQL not reachable — fall back to local SQLite database
            if code in (2003, 2002) or "refused" in str(exc).lower() or "Can't connect" in str(exc):
                app.logger.warning("MySQL unavailable, falling back to SQLite.")
                from database.sqlite_db import get_sqlite_cursor
                return get_sqlite_cursor()
            raise
        return conn, conn.cursor()

def close_db(conn, cur):
    """Safely commit & close DB connection."""
    try:
        if hasattr(conn, "commit"):
            conn.commit()
        if hasattr(cur, "close"):
            cur.close()
        if hasattr(conn, "close") and USE_PYMYSQL:
            conn.close()
    except Exception as e:
        app.logger.error(f"Error closing DB: {e}")


def valid_coordinates(lat, lon):
    """Return True only for real geographic coordinates, never the old 0/0 placeholder."""
    try:
        lat = float(lat)
        lon = float(lon)
        return -90 <= lat <= 90 and -180 <= lon <= 180 and not (lat == 0 and lon == 0)
    except (TypeError, ValueError):
        return False


def upsert_customer_location(customer_id, address, latitude, longitude):
    """Safely update the customer's single private preferred location."""
    conn, cur = get_db_cursor()
    cur.execute("SELECT id FROM customer_locations WHERE customer_id = %s LIMIT 1", (customer_id,))
    existing = cur.fetchone()
    if existing:
        cur.execute("""
            UPDATE customer_locations
            SET address=%s, latitude=%s, longitude=%s, updated_at=CURRENT_TIMESTAMP
            WHERE id=%s
        """, (address, latitude, longitude, existing["id"]))
    else:
        cur.execute("""
            INSERT INTO customer_locations (customer_id, address, latitude, longitude)
            VALUES (%s, %s, %s, %s)
        """, (customer_id, address, latitude, longitude))
    close_db(conn, cur)


def geocode_address(address):
    """Best-effort OpenStreetMap Nominatim geocoding; callers must provide fallback UI."""
    if not address:
        return None
    try:
        query = urllib.parse.urlencode({"q": address, "format": "jsonv2", "limit": 1})
        req = urllib.request.Request(
            "https://nominatim.openstreetmap.org/search?" + query,
            headers={"User-Agent": "ServiceSphere/1.0 location-feature"}
        )
        with urllib.request.urlopen(req, timeout=6) as response:
            results = json.loads(response.read().decode("utf-8"))
        if results:
            lat = float(results[0]["lat"])
            lon = float(results[0]["lon"])
            if valid_coordinates(lat, lon):
                return lat, lon
    except Exception as e:
        app.logger.info("Address geocoding unavailable: %s", e)
    return None


def fetch_osrm_route(start_lat, start_lon, end_lat, end_lon):
    """Fetch a driving route from OSRM. Returns GeoJSON geometry + distance/duration."""
    if not all(valid_coordinates(a, b) for a, b in [
        (start_lat, start_lon), (end_lat, end_lon)
    ]):
        return None
    try:
        coords = f"{float(start_lon)},{float(start_lat)};{float(end_lon)},{float(end_lat)}"
        url = f"https://router.project-osrm.org/route/v1/driving/{coords}?overview=full&geometries=geojson"
        req = urllib.request.Request(url, headers={"User-Agent": "ServiceSphere/1.0 routing"})
        with urllib.request.urlopen(req, timeout=8) as response:
            data = json.loads(response.read().decode("utf-8"))
        if data.get("code") != "Ok" or not data.get("routes"):
            return None
        route = data["routes"][0]
        return {
            "distance_km": round(float(route["distance"]) / 1000, 2),
            "duration_min": round(float(route["duration"]) / 60),
            "geometry": route.get("geometry")
        }
    except Exception as e:
        app.logger.info("OSRM route unavailable: %s", e)
        return None

# Helper Auth Decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role_name):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please log in to access this page.", "warning")
                return redirect(url_for("login"))
            if session.get("role") != role_name and session.get("role") != "admin":
                flash("Unauthorized access.", "danger")
                return abort(403)
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def admin_required(f):
    """Dedicated admin guard: unauthenticated users go to the Admin Login page."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id") or session.get("role") != "admin":
            flash("Administrator login required.", "warning")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated_function

# Helper Context Processors
def current_user():
    return {
        "id": session.get("user_id"),
        "name": session.get("name"),
        "email": session.get("email"),
        "role": session.get("role")
    }

@app.context_processor
def inject_globals():
    unread_count = 0
    if session.get("user_id"):
        try:
            conn, cur = get_db_cursor()
            cur.execute("SELECT COUNT(*) AS c FROM notifications WHERE user_id=%s AND is_read=0", (session["user_id"],))
            row = cur.fetchone()
            unread_count = row["c"] if row else 0
            close_db(conn, cur)
        except Exception:
            unread_count = 0
    return {
        "current_user": current_user(),
        "unread_notifications_count": unread_count,
        "current_date": date.today().isoformat()
    }

def create_notification(user_id, message):
    """Helper to post notifications safely if table exists."""
    try:
        conn, cur = get_db_cursor()
        cur.execute("INSERT INTO notifications (user_id, message) VALUES (%s, %s)", (user_id, message))
        close_db(conn, cur)
    except Exception as e:
        app.logger.debug(f"Notification skipped: {e}")

# -------------------------------------------------------------------
# PUBLIC ROUTES
# -------------------------------------------------------------------

@app.route("/")
def home():
    conn, cur = get_db_cursor()
    # Featured Verified Providers
    cur.execute("""
        SELECT p.*, u.name, u.phone, u.email,
               COALESCE(AVG(r.rating), 0) AS avg_rating,
               COUNT(r.id) AS review_count,
               COALESCE(AVG(ra.sentiment_score), 80) AS avg_sentiment_score
        FROM providers p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN reviews r ON r.provider_id = p.id
        LEFT JOIN review_analysis ra ON ra.review_id = r.id
        WHERE p.verified = 1
        GROUP BY p.id
        ORDER BY avg_rating DESC, p.experience_years DESC
        LIMIT 6
    """)
    featured_providers = cur.fetchall()

    # Distinct categories with pro counts
    cur.execute("""
        SELECT category, COUNT(*) as pro_count
        FROM providers
        WHERE verified = 1
        GROUP BY category
        ORDER BY category
    """)
    category_counts = cur.fetchall()
    
    # Dynamic Statistics
    cur.execute("SELECT COUNT(*) AS total_pros FROM providers WHERE verified = 1")
    total_pros = (cur.fetchone() or {}).get("total_pros", 0)

    cur.execute("SELECT COUNT(*) AS total_bookings FROM bookings")
    total_bookings = (cur.fetchone() or {}).get("total_bookings", 0)

    cur.execute("SELECT COALESCE(AVG(rating), 4.8) AS avg_sys_rating FROM reviews")
    avg_sys_rating = float((cur.fetchone() or {}).get("avg_sys_rating", 4.8) or 4.8)

    cur.execute("SELECT COUNT(DISTINCT category) AS total_categories FROM providers")
    total_categories = (cur.fetchone() or {}).get("total_categories", 0)

    close_db(conn, cur)

    popular_cards = [
        {"name": "Electrician", "icon": "fa-bolt", "desc": "Wiring, repairs, short circuit fixes & LED setups"},
        {"name": "Plumber", "icon": "fa-faucet-drip", "desc": "Leak repairs, pipe fittings, tank cleaning & sanitary"},
        {"name": "Home Cleaning", "icon": "fa-broom", "desc": "Deep cleaning, sofa shampooing & kitchen degreasing"},
        {"name": "AC Repair", "icon": "fa-snowflake", "desc": "AC servicing, gas refilling, copper piping & installation"},
        {"name": "Carpenter", "icon": "fa-hammer", "desc": "Custom wooden furniture, doors, locks & modular fitting"},
        {"name": "Painter", "icon": "fa-paint-roller", "desc": "Interior wall painting, texture finish & waterproofing"},
        {"name": "Mechanic", "icon": "fa-wrench", "desc": "Two-wheeler & car breakdown assistance & oil changes"},
        {"name": "Appliance Repair", "icon": "fa-plug", "desc": "Washing machine, microwave, fridge & TV repairs"}
    ]

    return render_template(
        "index.html",
        providers=featured_providers,
        categories=category_counts,
        popular_cards=popular_cards,
        stats={
            "total_pros": max(total_pros, 500) if total_pros < 5 else total_pros,
            "total_bookings": max(total_bookings, 1200) if total_bookings < 5 else total_bookings,
            "avg_rating": round(avg_sys_rating, 1),
            "total_categories": max(total_categories, 20) if total_categories < 3 else total_categories
        }
    )

@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        role = request.form.get("role", "customer")

        if not name or not email or not password:
            flash("Please fill in all required fields.", "danger")
            return redirect(url_for("register"))

        conn, cur = get_db_cursor()
        cur.execute("SELECT id FROM users WHERE email = %s", (email,))
        if cur.fetchone():
            close_db(conn, cur)
            flash("Email address is already registered. Please login.", "warning")
            return redirect(url_for("register"))

        hashed_pw = generate_password_hash(password)
        cur.execute(
            "INSERT INTO users (name, email, password, phone, role) VALUES (%s, %s, %s, %s, %s)",
            (name, email, hashed_pw, phone, role)
        )
        user_id = cur.lastrowid

        if role == "provider":
            category = request.form.get("category", "General Service")
            experience = int(request.form.get("experience_years", 0) or 0)
            address = request.form.get("address", "").strip()
            description = request.form.get("description", "Professional service provider available for local bookings.")
            latitude = request.form.get("latitude", type=float)
            longitude = request.form.get("longitude", type=float)

            if not address or not valid_coordinates(latitude, longitude):
                cur.execute("DELETE FROM users WHERE id = %s", (user_id,))
                close_db(conn, cur)
                flash("Provider registration requires a business address and valid map location.", "danger")
                return redirect(url_for("register"))

            cur.execute("""
                INSERT INTO providers
                (user_id, category, description, experience_years, address, latitude, longitude, availability, verified)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'Available', 0)
            """, (user_id, category, description, experience, address, latitude, longitude))
            
            create_notification(1, f"New provider registration pending verification: {name} ({category}).")

        close_db(conn, cur)
        create_notification(user_id, f"Welcome to ServiceSphere, {name}! Your account has been created.")
        flash("Registration successful! Please log in to continue.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn, cur = get_db_cursor()
        cur.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cur.fetchone()
        close_db(conn, cur)

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["email"] = user["email"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['name']}!", "success")
            
            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))
            next_url = request.args.get("next")
            return redirect(next_url or url_for("dashboard"))

        flash("Invalid email address or password.", "danger")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out successfully.", "info")
    return redirect(url_for("home"))

# -------------------------------------------------------------------
# CUSTOMER LOCATION & ROUTING
# -------------------------------------------------------------------

@app.route("/customer/location", methods=["POST"])
@login_required
def save_customer_location():
    if session.get("role") != "customer":
        flash("Only customer accounts can save customer locations.", "danger")
        return redirect(url_for("dashboard"))
    address = request.form.get("address", "").strip()
    lat = request.form.get("latitude", type=float)
    lon = request.form.get("longitude", type=float)

    if not address:
        flash("Please enter your service address.", "danger")
        return redirect(url_for("dashboard"))

    # If the customer entered only an address, try to resolve it through OpenStreetMap.
    if not valid_coordinates(lat, lon):
        geocoded = geocode_address(address)
        if geocoded:
            lat, lon = geocoded

    if not valid_coordinates(lat, lon):
        flash("We could not determine the map coordinates for that address. Please use GPS or select the point on the map.", "warning")
        return redirect(url_for("dashboard"))

    try:
        upsert_customer_location(session["user_id"], address, round(lat, 7), round(lon, 7))
        flash("Your private location was saved successfully.", "success")
    except Exception as e:
        app.logger.error("Customer location save error: %s", e)
        flash("Could not save your location. Please try again.", "danger")
    return redirect(url_for("dashboard"))


@app.route("/api/route")
def api_route():
    start_lat = request.args.get("start_lat", type=float)
    start_lon = request.args.get("start_lon", type=float)
    end_lat = request.args.get("end_lat", type=float)
    end_lon = request.args.get("end_lon", type=float)
    route = fetch_osrm_route(start_lat, start_lon, end_lat, end_lon)
    if not route:
        return jsonify({"success": False, "error": "Routing service unavailable."}), 503
    return jsonify({"success": True, **route})


# -------------------------------------------------------------------
# PROVIDER LISTING, MAP & AI RECOMMENDATION
# -------------------------------------------------------------------

@app.route("/providers")
def providers():
    category = request.args.get("category", "").strip()
    city = request.args.get("city", "").strip()
    q = request.args.get("q", "").strip()
    min_rating = float(request.args.get("min_rating", 0) or 0)
    min_exp = int(request.args.get("min_exp", 0) or 0)
    availability = request.args.get("availability", "").strip()
    sort_by = request.args.get("sort", "recommended")
    user_lat = request.args.get("user_lat", type=float)
    user_lon = request.args.get("user_lon", type=float)

    conn, cur = get_db_cursor()

    sql = """
        SELECT p.*, u.name, u.phone, u.email,
               COALESCE(AVG(r.rating), 0) AS avg_rating,
               COUNT(r.id) AS review_count,
               COALESCE(AVG(ra.sentiment_score), 80) AS avg_sentiment_score
        FROM providers p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN reviews r ON r.provider_id = p.id
        LEFT JOIN review_analysis ra ON ra.review_id = r.id
        WHERE p.verified = 1
    """
    params = []

    if category:
        sql += " AND p.category = %s"
        params.append(category)

    if city:
        sql += " AND p.address LIKE %s"
        params.append(f"%{city}%")

    if q:
        sql += " AND (u.name LIKE %s OR p.category LIKE %s OR p.description LIKE %s)"
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])

    if availability:
        sql += " AND p.availability = %s"
        params.append(availability)

    if min_exp > 0:
        sql += " AND p.experience_years >= %s"
        params.append(min_exp)

    sql += " GROUP BY p.id"

    if min_rating > 0:
        sql += " HAVING avg_rating >= %s"
        params.append(min_rating)

    cur.execute(sql, tuple(params))
    raw_results = cur.fetchall()

    # Get distinct categories for filter sidebar
    cur.execute("SELECT DISTINCT category FROM providers WHERE verified = 1 ORDER BY category")
    categories = [row["category"] for row in cur.fetchall()]

    close_db(conn, cur)

    # Calculate transparent scoring and distance via recommendation engine
    scored_results = recommend_providers(
        raw_results, category=category, city=city, user_lat=user_lat, user_lon=user_lon
    )

    # Custom Sort Ordering
    if sort_by == "nearest":
        scored_results.sort(key=lambda x: (x.get("distance_km") is None, x.get("distance_km") or 9999))
    elif sort_by == "highest_rated":
        scored_results.sort(key=lambda x: float(x.get("avg_rating") or 0), reverse=True)
    elif sort_by == "experience":
        scored_results.sort(key=lambda x: int(x.get("experience_years") or 0), reverse=True)
    elif sort_by == "newest":
        scored_results.sort(key=lambda x: int(x.get("id") or 0), reverse=True)

    return render_template(
        "providers.html",
        providers=scored_results,
        categories=categories,
        user_lat=user_lat,
        user_lon=user_lon,
        filters={
            "category": category,
            "city": city,
            "q": q,
            "min_rating": min_rating,
            "min_exp": min_exp,
            "availability": availability,
            "sort": sort_by
        }
    )

@app.route("/recommend")
def recommend():
    category = request.args.get("category", "")
    city = request.args.get("city", "")
    prompt_text = request.args.get("prompt", "").strip()
    user_lat = request.args.get("user_lat", type=float)
    user_lon = request.args.get("user_lon", type=float)
    
    conn, cur = get_db_cursor()
    cur.execute("""
        SELECT p.*, u.name, u.phone, u.email,
               COALESCE(AVG(r.rating), 0) AS avg_rating,
               COUNT(r.id) AS review_count,
               COALESCE(AVG(ra.sentiment_score), 80) AS avg_sentiment_score
        FROM providers p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN reviews r ON r.provider_id = p.id
        LEFT JOIN review_analysis ra ON ra.review_id = r.id
        WHERE p.verified = 1
        GROUP BY p.id
    """)
    raw_providers = cur.fetchall()

    cur.execute("SELECT DISTINCT category FROM providers WHERE verified = 1 ORDER BY category")
    categories = [row["category"] for row in cur.fetchall()]
    close_db(conn, cur)

    recommended = recommend_providers(
        raw_providers, category=category, city=city, user_lat=user_lat, user_lon=user_lon, prompt_text=prompt_text
    )
    
    return render_template(
        "providers.html",
        providers=recommended,
        categories=categories,
        is_recommendation=True,
        prompt_text=prompt_text,
        category=category,
        city=city,
        user_lat=user_lat,
        user_lon=user_lon
    )

@app.route("/provider/<int:provider_id>")
def provider_detail(provider_id):
    conn, cur = get_db_cursor()
    cur.execute("""
        SELECT p.*, u.name, u.email, u.phone, u.created_at AS member_since,
               COALESCE(AVG(r.rating), 0) AS avg_rating,
               COUNT(r.id) AS review_count
        FROM providers p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN reviews r ON r.provider_id = p.id
        WHERE p.id = %s
        GROUP BY p.id
    """, (provider_id,))
    provider = cur.fetchone()

    if not provider:
        close_db(conn, cur)
        flash("Provider profile not found.", "warning")
        return redirect(url_for("providers"))

    # Fetch reviews joined with AI sentiment analysis
    cur.execute("""
        SELECT r.*, u.name AS customer_name, ra.sentiment, ra.sentiment_score, ra.summary, ra.aspect_data
        FROM reviews r
        JOIN users u ON r.customer_id = u.id
        LEFT JOIN review_analysis ra ON ra.review_id = r.id
        WHERE r.provider_id = %s
        ORDER BY r.created_at DESC
    """, (provider_id,))
    reviews = cur.fetchall()

    # Calculate AI Review Insights
    ai_insights = get_review_insights(reviews)

    # A customer's own saved location is loaded only for that customer.
    customer_location = None
    customer_distance_km = None
    customer_distance_label = None
    if session.get("user_id") and session.get("role") == "customer":
        cur.execute("""
            SELECT id, address, latitude, longitude
            FROM customer_locations
            WHERE customer_id = %s
            LIMIT 1
        """, (session["user_id"],))
        customer_location = cur.fetchone()
        if customer_location and valid_coordinates(customer_location["latitude"], customer_location["longitude"]) and valid_coordinates(provider["latitude"], provider["longitude"]):
            customer_distance_km = haversine_distance(
                customer_location["latitude"], customer_location["longitude"],
                provider["latitude"], provider["longitude"]
            )
            customer_distance_label = format_distance(customer_distance_km)

    # Check if logged in customer can review (has a completed booking)
    can_review = False
    if session.get("user_id") and session.get("role") == "customer":
        cur.execute("""
            SELECT id FROM bookings
            WHERE customer_id = %s AND provider_id = %s AND status = 'Completed'
            LIMIT 1
        """, (session["user_id"], provider_id))
        if cur.fetchone():
            can_review = True

    close_db(conn, cur)

    return render_template(
        "provider_detail.html",
        provider=provider,
        reviews=reviews,
        ai_insights=ai_insights,
        can_review=can_review,
        customer_location=customer_location,
        customer_distance_km=customer_distance_km,
        customer_distance_label=customer_distance_label
    )

@app.route("/book/<int:provider_id>", methods=["POST"])
@login_required
def book(provider_id):
    if session.get("role") != "customer":
        flash("Only customer accounts can submit booking requests.", "warning")
        return redirect(url_for("provider_detail", provider_id=provider_id))

    service_date = request.form.get("service_date")
    message = request.form.get("message", "").strip()
    service_address = request.form.get("service_address", "").strip()
    try:
        service_latitude = float(request.form.get("service_latitude")) if request.form.get("service_latitude") else None
        service_longitude = float(request.form.get("service_longitude")) if request.form.get("service_longitude") else None
    except (TypeError, ValueError):
        service_latitude = service_longitude = None

    if not service_date:
        flash("Please select a valid service date.", "danger")
        return redirect(url_for("provider_detail", provider_id=provider_id))

    if service_latitude is None or service_longitude is None:
        geocoded = geocode_address(service_address)
        if geocoded:
            service_latitude, service_longitude = geocoded

    if not valid_coordinates(service_latitude, service_longitude):
        flash("Please use GPS or select the service point on the map so this booking has a valid location.", "warning")
        return redirect(url_for("provider_detail", provider_id=provider_id))

    conn, cur = get_db_cursor()
    cur.execute("""
        SELECT p.id, p.user_id, u.name AS provider_name
        FROM providers p
        JOIN users u ON p.user_id = u.id
        WHERE p.id = %s
    """, (provider_id,))
    provider = cur.fetchone()
    if not provider:
        close_db(conn, cur)
        flash("Provider not found.", "danger")
        return redirect(url_for("providers"))

    if service_latitude is not None and service_longitude is not None and not valid_coordinates(service_latitude, service_longitude):
        service_latitude = service_longitude = None

    if not service_address:
        flash("Please provide the customer service address.", "danger")
        close_db(conn, cur)
        return redirect(url_for("provider_detail", provider_id=provider_id))

    # Booking-specific location is private and immutable from the customer's profile location.
    cur.execute("""
        INSERT INTO bookings
        (customer_id, provider_id, service_date, message, service_address, service_latitude, service_longitude, status)
        VALUES (%s, %s, %s, %s, %s, %s, %s, 'Pending')
    """, (session["user_id"], provider_id, service_date, message, service_address, service_latitude, service_longitude))

    # Also keep the customer's latest preferred location for future bookings.
    if service_latitude is not None and service_longitude is not None:
        try:
            cur.execute("SELECT id FROM customer_locations WHERE customer_id = %s LIMIT 1", (session["user_id"],))
            existing_location = cur.fetchone()
            if existing_location:
                cur.execute("""
                    UPDATE customer_locations
                    SET address=%s, latitude=%s, longitude=%s, updated_at=CURRENT_TIMESTAMP
                    WHERE id=%s
                """, (service_address, service_latitude, service_longitude, existing_location["id"]))
            else:
                cur.execute("""
                    INSERT INTO customer_locations (customer_id, address, latitude, longitude)
                    VALUES (%s, %s, %s, %s)
                """, (session["user_id"], service_address, service_latitude, service_longitude))
        except Exception as e:
            app.logger.warning(f"Customer location preference could not be saved: {e}")

    close_db(conn, cur)

    create_notification(provider["user_id"], f"New ServiceSphere booking request received from {session['name']} for {service_date}.")
    create_notification(session["user_id"], f"Your booking request for {provider['provider_name']} has been submitted successfully.")

    flash("Your booking request has been sent to the provider!", "success")
    return redirect(url_for("dashboard"))

@app.route("/booking/<int:booking_id>/status", methods=["POST"])
@login_required
def update_booking(booking_id):
    new_status = request.form.get("status")
    allowed_statuses = ["Pending", "Accepted", "In Progress", "Completed", "Cancelled"]
    if new_status not in allowed_statuses:
        flash("Invalid status specified.", "danger")
        return redirect(url_for("dashboard"))

    conn, cur = get_db_cursor()
    cur.execute("""
        SELECT b.*, p.user_id AS provider_user_id, u.name AS provider_name
        FROM bookings b
        JOIN providers p ON b.provider_id = p.id
        JOIN users u ON p.user_id = u.id
        WHERE b.id = %s
    """, (booking_id,))
    booking = cur.fetchone()

    if not booking:
        close_db(conn, cur)
        flash("Booking request not found.", "danger")
        return redirect(url_for("dashboard"))

    user_id = session.get("user_id")
    role = session.get("role")
    is_provider_owner = (role == "provider" and booking["provider_user_id"] == user_id)
    is_customer_owner = (role == "customer" and booking["customer_id"] == user_id)

    if not (is_provider_owner or is_customer_owner or role == "admin"):
        close_db(conn, cur)
        flash("Unauthorized action.", "danger")
        return redirect(url_for("dashboard"))

    cur.execute("UPDATE bookings SET status = %s WHERE id = %s", (new_status, booking_id))
    close_db(conn, cur)

    if new_status == "Accepted":
        create_notification(booking["customer_id"], f"Your booking for {booking['provider_name']} on {booking['service_date']} was ACCEPTED.")
    elif new_status == "Completed":
        create_notification(booking["customer_id"], f"Your booking with {booking['provider_name']} was marked COMPLETED. Please leave a review!")
    elif new_status == "Cancelled":
        notify_target = booking["customer_id"] if is_provider_owner else booking["provider_user_id"]
        create_notification(notify_target, f"Booking #{booking_id} with {booking['provider_name']} has been CANCELLED.")

    flash(f"Booking status updated to '{new_status}'.", "success")
    return redirect(url_for("dashboard"))

@app.route("/review/<int:provider_id>", methods=["POST"])
@login_required
def review(provider_id):
    if session.get("role") != "customer":
        flash("Only customers can submit reviews.", "danger")
        return redirect(url_for("provider_detail", provider_id=provider_id))

    rating = int(request.form.get("rating", 5))
    comment = request.form.get("comment", "").strip()

    if not (1 <= rating <= 5) or not comment:
        flash("Please provide a valid rating (1-5 stars) and comment.", "danger")
        return redirect(url_for("provider_detail", provider_id=provider_id))

    conn, cur = get_db_cursor()
    cur.execute("""
        INSERT INTO reviews (customer_id, provider_id, rating, comment)
        VALUES (%s, %s, %s, %s)
    """, (session["user_id"], provider_id, rating, comment))
    review_id = cur.lastrowid
    
    # Run AI Review Analysis
    ai_res = analyze_review(comment)
    try:
        cur.execute("""
            INSERT INTO review_analysis (review_id, sentiment, sentiment_score, summary, aspect_data)
            VALUES (%s, %s, %s, %s, %s)
        """, (review_id, ai_res["sentiment"], ai_res["sentiment_score"], ai_res["summary"], json.dumps(ai_res["aspects"])))
    except Exception as e:
        app.logger.error(f"AI review analysis insert error: {e}")

    cur.execute("SELECT user_id FROM providers WHERE id = %s", (provider_id,))
    p_info = cur.fetchone()
    close_db(conn, cur)

    if p_info:
        create_notification(p_info["user_id"], f"New {rating}-star review received from {session['name']}!")

    flash("Thank you for your feedback!", "success")
    return redirect(url_for("provider_detail", provider_id=provider_id))

@app.route("/dashboard")
@login_required
def dashboard():
    role = session.get("role")
    user_id = session.get("user_id")
    conn, cur = get_db_cursor()

    if role == "customer":
        cur.execute("""
            SELECT b.*, p.category, p.address, p.latitude AS provider_latitude, p.longitude AS provider_longitude,
                   u.name AS provider_name, u.phone AS provider_phone
            FROM bookings b
            JOIN providers p ON b.provider_id = p.id
            JOIN users u ON p.user_id = u.id
            WHERE b.customer_id = %s
            ORDER BY b.created_at DESC
        """, (user_id,))
        bookings = cur.fetchall()

        cur.execute("""
            SELECT id, address, latitude, longitude, updated_at
            FROM customer_locations
            WHERE customer_id = %s
            LIMIT 1
        """, (user_id,))
        customer_location = cur.fetchone()

        total_bookings = len(bookings)
        upcoming = len([b for b in bookings if b["status"] in ["Pending", "Accepted"]])
        completed = len([b for b in bookings if b["status"] == "Completed"])
        cancelled = len([b for b in bookings if b["status"] == "Cancelled"])

        notifications = []
        try:
            cur.execute("SELECT * FROM notifications WHERE user_id = %s ORDER BY created_at DESC LIMIT 10", (user_id,))
            notifications = cur.fetchall()
        except Exception:
            notifications = []

        close_db(conn, cur)

        return render_template(
            "customer_dashboard.html",
            bookings=bookings,
            customer_location=customer_location,
            notifications=notifications,
            stats={
                "total": total_bookings,
                "upcoming": upcoming,
                "completed": completed,
                "cancelled": cancelled
            }
        )

    elif role == "provider":
        cur.execute("SELECT p.*, u.name FROM providers p JOIN users u ON p.user_id = u.id WHERE p.user_id = %s", (user_id,))
        provider = cur.fetchone()

        if not provider:
            close_db(conn, cur)
            flash("Provider profile not found.", "danger")
            return redirect(url_for("home"))

        cur.execute("""
            SELECT b.*, u.name AS customer_name, u.email AS customer_email, u.phone AS customer_phone
            FROM bookings b
            JOIN users u ON b.customer_id = u.id
            WHERE b.provider_id = %s
            ORDER BY b.created_at DESC
        """, (provider["id"],))
        bookings = cur.fetchall()

        cur.execute("SELECT COALESCE(AVG(rating), 0) AS avg_r, COUNT(*) AS r_count FROM reviews WHERE provider_id = %s", (provider["id"],))
        r_stats = cur.fetchone()

        total_req = len(bookings)
        pending_req = len([b for b in bookings if b["status"] == "Pending"])
        accepted_jobs = len([b for b in bookings if b["status"] == "Accepted"])
        completed_jobs = len([b for b in bookings if b["status"] == "Completed"])

        close_db(conn, cur)

        return render_template(
            "provider_dashboard.html",
            provider=provider,
            bookings=bookings,
            stats={
                "total": total_req,
                "pending": pending_req,
                "accepted": accepted_jobs,
                "completed": completed_jobs,
                "avg_rating": round(float(r_stats["avg_r"] or 0), 1),
                "review_count": r_stats["r_count"]
            }
        )

    elif role == "admin":
        return redirect(url_for("admin_dashboard"))

    return redirect(url_for("home"))

@app.route("/provider-profile", methods=["GET", "POST"])
@login_required
@role_required("provider")
def provider_profile():
    conn, cur = get_db_cursor()
    cur.execute("SELECT p.*, u.name, u.phone, u.email FROM providers p JOIN users u ON p.user_id = u.id WHERE p.user_id = %s", (session["user_id"],))
    provider = cur.fetchone()

    if not provider:
        cur.execute("""
            INSERT INTO providers (user_id, category, description, experience_years, address, availability, verified)
            VALUES (%s, 'General Service', 'Update your service details', 0, '', 'Available', 0)
        """, (session["user_id"],))
        conn.commit()
        cur.execute("SELECT p.*, u.name, u.phone, u.email FROM providers p JOIN users u ON p.user_id = u.id WHERE p.user_id = %s", (session["user_id"],))
        provider = cur.fetchone()

    if request.method == "POST":
        provider_name = request.form.get("name", "").strip() or request.form.get("service_title", "").strip()
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip()
        experience_years = int(request.form.get("experience_years", 0) or 0)
        address = request.form.get("address", "").strip()
        availability = request.form.get("availability", "Available")
        phone = request.form.get("phone", "").strip()
        latitude = request.form.get("latitude", type=float)
        longitude = request.form.get("longitude", type=float)

        if provider_name or phone:
            cur.execute("UPDATE users SET name = COALESCE(NULLIF(%s, ''), name), phone = COALESCE(NULLIF(%s, ''), phone) WHERE id = %s",
                        (provider_name, phone, session["user_id"]))
            session["name"] = provider_name or session["name"]

        location_valid = valid_coordinates(latitude, longitude)
        if request.form.get("save_location") and not location_valid:
            close_db(conn, cur)
            flash("Please select a valid business location on the map or use your current location.", "danger")
            return redirect(url_for("provider_profile"))

        if latitude is not None and longitude is not None:
            if not location_valid:
                close_db(conn, cur)
                flash("The saved coordinates are invalid. Please choose the location again.", "danger")
                return redirect(url_for("provider_profile"))
            cur.execute("""
                UPDATE providers
                SET category = %s, description = %s, experience_years = %s, address = %s, availability = %s, latitude = %s, longitude = %s
                WHERE id = %s
            """, (category, description, experience_years, address, availability, latitude, longitude, provider["id"]))
        else:
            cur.execute("""
                UPDATE providers
                SET category = %s, description = %s, experience_years = %s, address = %s, availability = %s
                WHERE id = %s
            """, (category, description, experience_years, address, availability, provider["id"]))

        close_db(conn, cur)
        flash("Business location saved successfully!" if request.form.get("save_location") else "Provider profile updated successfully!", "success")
        return redirect(url_for("provider_profile"))

    close_db(conn, cur)
    return render_template("provider_profile.html", provider=provider)

@app.route("/provider/toggle-availability", methods=["POST"])
@login_required
@role_required("provider")
def toggle_availability():
    conn, cur = get_db_cursor()
    cur.execute("SELECT id, availability FROM providers WHERE user_id = %s", (session["user_id"],))
    provider = cur.fetchone()
    if provider:
        new_status = "Unavailable" if provider["availability"] == "Available" else "Available"
        cur.execute("UPDATE providers SET availability = %s WHERE id = %s", (new_status, provider["id"]))
        close_db(conn, cur)
        return jsonify({"success": True, "availability": new_status})
    close_db(conn, cur)
    return jsonify({"success": False, "error": "Provider record not found"}), 404

# -------------------------------------------------------------------
# ADMIN PORTAL & MANAGEMENT
# -------------------------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("user_id") and session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))
        
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn, cur = get_db_cursor()
        cur.execute("SELECT * FROM users WHERE email = %s AND role = 'admin'", (email,))
        user = cur.fetchone()
        close_db(conn, cur)

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["email"] = user["email"]
            session["role"] = user["role"]
            flash(f"Welcome to Admin Portal, {user['name']}!", "success")
            return redirect(url_for("admin_dashboard"))

        flash("Invalid administrator credentials or unauthorized role.", "danger")

    return render_template("admin_login.html")

@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("Administrator session ended.", "info")
    return redirect(url_for("admin_login"))

@app.route("/admin")
@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn, cur = get_db_cursor()

    # Metrics
    cur.execute("SELECT COUNT(*) AS c FROM users")
    total_users = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM users WHERE role = 'provider'")
    total_providers = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM users WHERE role = 'customer'")
    total_customers = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM providers WHERE verified = 1")
    verified_providers = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM providers WHERE verified = 0")
    pending_providers_count = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM bookings")
    total_bookings = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM bookings WHERE status = 'Completed'")
    completed_bookings = cur.fetchone()["c"]

    cur.execute("SELECT COUNT(*) AS c FROM bookings WHERE status = 'Cancelled'")
    cancelled_bookings = cur.fetchone()["c"]

    cur.execute("SELECT COALESCE(AVG(rating), 4.8) AS c FROM reviews")
    avg_rating = round(float(cur.fetchone()["c"]), 1)

    # Chart Data 1: Category counts
    cur.execute("SELECT category, COUNT(*) as count FROM providers GROUP BY category")
    cat_rows = cur.fetchall()
    cat_labels = [r["category"] for r in cat_rows]
    cat_counts = [r["count"] for r in cat_rows]

    # Chart Data 2: Ratings distribution
    cur.execute("SELECT rating, COUNT(*) as count FROM reviews GROUP BY rating ORDER BY rating DESC")
    r_rows = cur.fetchall()
    r_map = {r["rating"]: r["count"] for r in r_rows}
    rating_counts = [r_map.get(5, 0), r_map.get(4, 0), r_map.get(3, 0), r_map.get(2, 0), r_map.get(1, 0)]

    # Pending Verification Queue
    cur.execute("""
        SELECT p.*, u.name, u.email, u.phone
        FROM providers p
        JOIN users u ON p.user_id = u.id
        WHERE p.verified = 0
        ORDER BY p.id DESC
    """)
    pending_providers = cur.fetchall()

    # All Providers
    cur.execute("""
        SELECT p.*, u.name, u.email, u.phone
        FROM providers p
        JOIN users u ON p.user_id = u.id
        ORDER BY p.id DESC
    """)
    all_providers = cur.fetchall()

    # All Users
    cur.execute("SELECT id, name, email, phone, role, created_at FROM users ORDER BY id DESC")
    all_users = cur.fetchall()

    # All Bookings
    cur.execute("""
        SELECT b.*, u1.name AS customer_name, u2.name AS provider_name
        FROM bookings b
        JOIN users u1 ON b.customer_id = u1.id
        JOIN providers p ON b.provider_id = p.id
        JOIN users u2 ON p.user_id = u2.id
        ORDER BY b.created_at DESC LIMIT 25
    """)
    all_bookings = cur.fetchall()

    # All Reviews with AI Analysis
    cur.execute("""
        SELECT r.*, u1.name AS customer_name, u2.name AS provider_name,
               ra.sentiment, ra.sentiment_score, ra.summary
        FROM reviews r
        JOIN users u1 ON r.customer_id = u1.id
        JOIN providers p ON r.provider_id = p.id
        JOIN users u2 ON p.user_id = u2.id
        LEFT JOIN review_analysis ra ON ra.review_id = r.id
        ORDER BY r.created_at DESC LIMIT 25
    """)
    all_reviews = cur.fetchall()

    close_db(conn, cur)

    return render_template(
        "admin_dashboard.html",
        stats={
            "users": total_users,
            "customers": total_customers,
            "providers": total_providers,
            "verified_providers": verified_providers,
            "pending_providers": pending_providers_count,
            "bookings": total_bookings,
            "completed_bookings": completed_bookings,
            "cancelled_bookings": cancelled_bookings,
            "avg_rating": avg_rating
        },
        chart_data={
            "categories": {"labels": cat_labels, "counts": cat_counts},
            "ratings": rating_counts
        },
        pending_providers=pending_providers,
        all_providers=all_providers,
        all_users=all_users,
        all_bookings=all_bookings,
        all_reviews=all_reviews
    )

@app.route("/admin/verify/<int:provider_id>", methods=["POST"])
@admin_required
def verify_provider(provider_id):
    conn, cur = get_db_cursor()
    cur.execute("SELECT p.user_id, u.name FROM providers p JOIN users u ON p.user_id = u.id WHERE p.id = %s", (provider_id,))
    p = cur.fetchone()
    if p:
        cur.execute("UPDATE providers SET verified = 1 WHERE id = %s", (provider_id,))
        close_db(conn, cur)
        create_notification(p["user_id"], f"Congratulations! Your provider profile for '{p['name']}' has been VERIFIED.")
        flash("Provider verified successfully!", "success")
    else:
        close_db(conn, cur)
        flash("Provider not found.", "danger")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/unverify/<int:provider_id>", methods=["POST"])
@admin_required
def unverify_provider(provider_id):
    conn, cur = get_db_cursor()
    cur.execute("UPDATE providers SET verified = 0 WHERE id = %s", (provider_id,))
    close_db(conn, cur)
    flash("Provider status set to unverified.", "warning")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/user/delete/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    if user_id == session.get("user_id"):
        flash("Action prevented: You cannot delete your own active administrator account!", "danger")
        return redirect(url_for("admin_dashboard"))

    conn, cur = get_db_cursor()
    cur.execute("DELETE FROM users WHERE id = %s AND role != 'admin'", (user_id,))
    close_db(conn, cur)
    flash("User account removed successfully.", "info")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/review/delete/<int:review_id>", methods=["POST"])
@admin_required
def delete_review(review_id):
    conn, cur = get_db_cursor()
    cur.execute("DELETE FROM reviews WHERE id = %s", (review_id,))
    close_db(conn, cur)
    flash("Review removed successfully.", "info")
    return redirect(url_for("admin_dashboard"))

@app.route("/notifications/mark-read", methods=["POST"])
@login_required
def mark_notifications_read():
    try:
        conn, cur = get_db_cursor()
        cur.execute("UPDATE notifications SET is_read = 1 WHERE user_id = %s", (session["user_id"],))
        close_db(conn, cur)
    except Exception:
        pass
    return jsonify({"success": True})

@app.route("/api/providers")
def api_providers():
    conn, cur = get_db_cursor()
    cur.execute("""
        SELECT p.id, p.category, p.address, p.latitude, p.longitude,
               u.name, COALESCE(AVG(r.rating), 0) AS avg_rating
        FROM providers p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN reviews r ON r.provider_id = p.id
        WHERE p.verified = 1
        GROUP BY p.id
    """)
    rows = cur.fetchall()
    close_db(conn, cur)
    return jsonify(rows)

# Custom Error Handlers
@app.errorhandler(403)
def forbidden_access(e):
    return render_template("error.html", error_message="HTTP 403 Forbidden: You do not have authorization to access this administrator resource."), 403

@app.errorhandler(404)
def page_not_found(e):
    return render_template("404.html"), 404

@app.errorhandler(500)
def internal_server_error(e):
    return render_template("500.html"), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "0").strip() in ("1", "true", "True")
    app.run(host="0.0.0.0", port=port, debug=debug)
