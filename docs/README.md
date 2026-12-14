# ServiceSphere 🛠️

**Tagline:** Trusted local professionals, just a few clicks away.

**ServiceSphere** is a modern, responsive local-services marketplace web application built with **Python Flask**, **MySQL**, **HTML5**, **CSS3**, and **JavaScript**.

---

## 🌟 Features Overview

- 🏡 **Modern Marketplace Home Page**: Hero section with service + location search, popular service category cards, 6 trust badges, and dynamic platform statistics.
- 👨‍🔧 **Provider Search & Filtering**: Filter local service providers by category, area/city, minimum rating, experience, and real-time availability status.
- ⚡ **Multi-Option Sorting**: Sort by Recommended (ML scoring), Highest Rated, Most Experienced, or Recently Added.
- 📅 **Complete Booking Lifecycle**: 5-stage booking workflow (`Pending` &rarr; `Accepted` &rarr; `In Progress` &rarr; `Completed` / `Cancelled`).
- 👤 **Customer Dashboard**: Overview metrics, upcoming booking highlights, booking history, notifications list, and review submission for completed jobs.
- 🛠️ **Provider Dashboard**: Request management, booking status transition triggers, profile editor, and instant availability toggle switch (`Available` / `Unavailable`).
- 🛡️ **Admin Dashboard**: Verification queue for new providers, user directory, booking overview, and review moderation.
- 🔔 **Notification System**: Automatic alerts triggered on booking creation, status changes, and reviews.
- 📱 **Mobile-First Responsive Design**: Optimized UI for mobile phones, tablets, laptops, and desktops.

---

## 🚀 Quick Setup Guide (Windows & VS Code)

### Prerequisites
- **Python 3.8+** installed on your system.
- **MySQL Server** (MySQL Workbench, XAMPP, or Command Line Client).
- **VS Code** (or your preferred IDE).

---

### Step 1: Open Project Directory
Open VS Code and navigate to the project directory:
```powershell
cd C:\Users\prati\.gemini\antigravity\scratch\Local_Service_Finder
```

---

### Step 2: Create and Activate Virtual Environment

Create a virtual environment named `venv`:
```powershell
python -m venv venv
```

Activate the virtual environment on Windows PowerShell:
```powershell
.\venv\Scripts\Activate.ps1
```
*(If execution policy blocks scripts, run `Set-ExecutionPolicy Unrestricted -Scope Process` first)*

---

### Step 3: Install Required Dependencies

Install all required Python packages using `pip`:
```powershell
pip install -r requirements.txt
```

---

### Step 4: Configure MySQL Database

1. Open your MySQL client (Command Line, MySQL Workbench, or XAMPP phpMyAdmin).
2. Execute the database schema file `database/schema.sql` to create tables:
```sql
SOURCE database/schema.sql;
```
3. Load sample seed data into the database using `database/seed.sql`:
```sql
SOURCE database/seed.sql;
```

---

### Step 5: Setup Environment Variables

Copy `.env.example` to `.env` in this project folder (next to `config.py` and `app.py`). The application loads that file with `python-dotenv`; it does not read a MySQL password from source code.

Required and supported names:

| Variable | Required | Default |
| :--- | :--- | :--- |
| `MYSQL_PASSWORD` | **Yes** | none (empty password is rejected) |
| `MYSQL_HOST` | No | `localhost` |
| `MYSQL_PORT` | No | `3306` |
| `MYSQL_USER` | No | `root` |
| `MYSQL_DATABASE` | No | `local_service_finder` |
| `MYSQL_DB` | No | alias for `MYSQL_DATABASE` |

```env
SECRET_KEY=servicesphere-secret-key-change-me

MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=YOUR_MYSQL_PASSWORD
MYSQL_DATABASE=local_service_finder
```

If `MYSQL_PASSWORD` is missing, the app raises a configuration error instead of connecting to MySQL with no password (`using password: NO`).

---

### Step 6: Run Flask Application

Start the development server:
```powershell
python app.py
```

Open your browser and visit:
👉 **[http://127.0.0.1:5000](http://127.0.0.1:5000)**

---

## Deploy on Render

1. Push the `ServiceSphere` folder (this directory, containing `app.py`) to a GitHub repository.
2. In the [Render Dashboard](https://dashboard.render.com/), choose **New → Blueprint** and connect that repo, or create **New → Web Service** and set:
   - **Root Directory:** leave empty if the repo root is this folder
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --workers 1 --timeout 120`
3. Environment variables:
   - `SECRET_KEY` — generate a random value
   - `USE_SQLITE=1` — uses the built-in SQLite demo database (data can reset on free-instance restarts)
   - Optional later: unset `USE_SQLITE` and set `MYSQL_HOST`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` for hosted MySQL
4. After the first deploy, open the `onrender.com` URL. Demo logins are listed below.

---

## 🔑 Pre-Configured Demo Credentials

All seed accounts use the default password: `password123`

| Account Role | Email Address | Password | Description |
| :--- | :--- | :--- | :--- |
| **System Admin** | `admin@localfinder.com` | `password123` | Admin Panel & Verification Management |
| **Provider (Electrician)** | `rahul@electrics.com` | `password123` | Rahul Electric Services |
| **Provider (Plumber)** | `shree@plumbing.com` | `password123` | Shree Plumbing Solutions |
| **Provider (Home Cleaning)** | `priya@cleanhome.com` | `password123` | Perfect Home Cleaning |
| **Provider (AC Repair)** | `amit@cooltech.com` | `password123` | CoolTech AC Services |
| **Customer** | `customer1@example.com` | `password123` | Rajesh Deshmukh (Customer account) |

---


## ✨ ServiceSphere Upgrade Features

- 🔐 Dedicated Admin Login at `/admin/login` with role-based protection.
- 🗺️ Leaflet + OpenStreetMap provider business/shop maps using the existing provider latitude/longitude.
- 📍 Provider dashboard/profile location editor with GPS, draggable marker, map selection, and explicit Save Location.
- 🏠 Private customer service location editor using the existing `customer_locations` table.
- 📅 Booking-specific customer service address/coordinates remain attached to each booking.
- 🧭 Customer → provider and assigned provider → customer routing through OSRM with external navigation fallback.
- 📏 Approximate Haversine distance labels, including metre formatting below 1 km.
- 🔒 Customer coordinates are excluded from public provider-search maps/API and exposed only to the customer, assigned provider, and authorized admins.
- 🗺️ Provider-search popups include View Profile, Book Now, Directions, verified status, and approximate distance.
- 🤖 Review sentiment analysis with an optional Gemini API and a local fallback.
- 🤖 Transparent provider recommendation engine using category match, rating, review sentiment, distance, experience, verification and availability.
- 🏷️ User-facing branding changed to **ServiceSphere**.

## ⚠️ Existing Database Upgrade

If you are upgrading the existing database, **do not run `database/seed.sql`**. The seed file clears sample tables and is intended only for a fresh demo database.

Instead run the safe migration: `database/migration.sql`. It creates only missing support tables and conditionally adds the three booking service-location columns; it does not delete existing users, providers, bookings, reviews, or location data. For this uploaded project, the required provider/customer/booking location structures are already present.

MySQL example:

```sql
SOURCE database/migration.sql;
```

Then start Flask:

```powershell
python app.py
```

Open:

- `http://127.0.0.1:5000/` — ServiceSphere
- `http://127.0.0.1:5000/login` — Customer/Provider login
- `http://127.0.0.1:5000/admin/login` — Admin login

For browser maps and location capture, allow location permission when prompted.

## 📁 File & Directory Structure

```
Local_Service_Finder/
├── app.py                      # Main Flask Backend Routes & Logic
├── config.py                   # Environment & DB Configuration
├── recommendation.py           # ML Provider Recommendation Scoring Engine
├── requirements.txt            # Python Dependencies
├── .env.example                # Sample Environment File
├── README.md                   # Setup Instructions & Documentation
├── database/
│   ├── schema.sql              # MySQL Database Schema
│   └── seed.sql                # Seed Data (Providers, Users, Bookings, Reviews)
├── static/
│   ├── css/
│   │   └── style.css           # Custom Marketplace CSS Framework
│   └── js/
│       └── app.js              # Interactive Frontend Functions & AJAX
└── templates/
    ├── base.html               # Master Page Layout & Navbar
    ├── index.html              # Redesigned Home Landing Page
    ├── providers.html          # Provider Marketplace Listing Page
    ├── provider_detail.html    # Provider Profile & Booking Modal
    ├── customer_dashboard.html  # Customer Dashboard & History
    ├── provider_dashboard.html  # Provider Dashboard & Requests
    ├── admin_dashboard.html     # Admin Panel & Moderation
    ├── provider_profile.html   # Provider Profile Editor
    ├── login.html              # Authentication Sign In Page
    ├── register.html           # Customer & Provider Registration Page
    ├── 404.html                # Custom 404 Error Page
    └── 500.html                # Custom 500 Error Page
```
