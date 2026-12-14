# ServiceSphere - Separated Project Architecture

This folder contains the ServiceSphere codebase categorized into distinct modular layers, fully configured to run directly out-of-the-box.

## Quick Start (How to Run)

To run the separated project:

```bash
# 1. Install dependencies (if not already installed)
pip install -r backend/requirements.txt

# 2. Run the application
python run.py
```

The application will start on **http://127.0.0.1:5000**.

## Directory Structure

### 1. rontend/
Contains all client-side UI files:
- **	emplates/**: All HTML/Jinja2 templates (e.g. dmin_dashboard.html, dmin_login.html, customer_dashboard.html, provider_dashboard.html, ase.html, etc.).
- **static/css/**: The complete stylesheet (style.css) with design tokens, responsive cards, and tabular formatting.
- **static/js/**: Client-side interactive scripts (pp.js).
- **static/uploads/**: Uploaded provider profile media and images.

### 2. ackend/
Contains the Python server-side application logic:
- **pp.py**: Main application routes, auth, session handling, API endpoints, error handling.
- **config.py**: App configuration, environment variable loader, database connection credentials.
- **
ecommendation.py**: Proximity matching & Haversine distance ranking algorithm.
- **services/review_ai.py**: AI review analysis and sentiment scoring engine.
- **
equirements.txt**: Python dependencies list.
- **.env & .env.example**: Environment secrets and configuration keys.

### 3. database/
Contains database definitions and migrations:
- **schema.sql**: Full MySQL database schema creation script.
- **seed.sql**: Initial seed data for users, providers, reviews, and bookings.
- **migration.sql & payment_migration.sql**: Schema updates and payment tracking tables.
- **sqlite_db.py**: SQLite compatibility engine and cursor wrapper.
- **local_service_finder.db**: Local SQLite database file for portable execution.

### 4. docs/
Contains guides and upgrade reports:
- **README.md**: Project overview.
- **LOCATION_UPGRADE_REPORT.md**: Geolocation & Leaflet map implementation details.
- **PAYMENT_AND_MODAL_SETUP.md**: Razorpay modal payment setup instructions.
- **UPGRADE_COMPLETE.md**: Summary of past upgrades.

### 5. config_and_deployment/
- **
ender.yaml**: Cloud deployment blueprint configuration for Render.
- **.gitignore**: Git ignore rules.
