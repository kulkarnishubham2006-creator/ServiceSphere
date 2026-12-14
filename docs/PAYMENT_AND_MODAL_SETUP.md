# ServiceSphere modal fix and Razorpay setup

## Booking modal fix
The booking modal styles in `static/css/style.css` now constrain the modal to the viewport and allow vertical scrolling. The map is shorter on desktop and mobile so the address, message, and action buttons are reachable.

## Payment groundwork (test mode only)
A safe schema migration is provided at `database/payment_migration.sql` and the Razorpay Python SDK is listed in `requirements.txt`. This migration creates payment tracking and an `agreed_amount` snapshot field. **This is groundwork, not a complete payment checkout integration**: do not accept real payments until Razorpay order creation, signature verification, webhook verification, customer UI, and provider payout arrangements have been implemented and tested.

### Apply migration
1. Back up the `local_service_finder` database first.
2. Open the SQL file in MySQL Workbench, confirm the selected database is `local_service_finder`, and run `database/payment_migration.sql`.
3. Do not run destructive reset commands.

### Install dependencies
PowerShell in the project folder:
```powershell
py -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```
If the venv already exists, do not recreate it; use the existing `venv\Scripts\python.exe`.

### Configure local environment
Copy `.env.example` to `.env` and fill in your local MySQL settings. Add Razorpay **test** key values only when you have them:
```env
RAZORPAY_KEY_ID=rzp_test_your_key_id
RAZORPAY_KEY_SECRET=your_test_secret
```
Never commit `.env` or expose the secret in browser JavaScript. Test credentials are obtained from the Razorpay Dashboard. This project does not yet process payments; the variables alone do not enable checkout.

### Run
```powershell
.\venv\Scripts\python.exe app.py
```
Open http://127.0.0.1:5000. Keep the terminal open.
