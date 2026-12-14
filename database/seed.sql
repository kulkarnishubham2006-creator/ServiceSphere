-- Local Services Finder Seed SQL File
USE local_service_finder;

-- Clear existing sample data safely
SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE notifications;
TRUNCATE TABLE reviews;
TRUNCATE TABLE bookings;
TRUNCATE TABLE providers;
TRUNCATE TABLE users;
SET FOREIGN_KEY_CHECKS = 1;

-- Password for all seed users is: password123
-- Hash: scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2

-- 1. Insert Users
INSERT INTO users (id, name, email, password, phone, role) VALUES
(1, 'System Administrator', 'admin@localfinder.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9876543210', 'admin'),
(2, 'Rahul Sharma', 'rahul@electrics.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822011223', 'provider'),
(3, 'Shree Patil', 'shree@plumbing.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822033445', 'provider'),
(4, 'Priya Kulkarni', 'priya@cleanhome.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822055667', 'provider'),
(5, 'Amit Verma', 'amit@cooltech.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822077889', 'provider'),
(6, 'Omkar Sutar', 'omkar@carpentry.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822099001', 'provider'),
(7, 'Vikram Shinde', 'vikram@mechanics.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822111222', 'provider'),
(8, 'Rajesh Deshmukh', 'customer1@example.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9988776655', 'customer'),
(9, 'Sneha Joshi', 'customer2@example.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9988665544', 'customer'),
(10, 'Sanjay Jadhav', 'sanjay@painter.com', 'scrypt:32768:8:1$IjwWTVNEb0MLKoxe$16145abae8ae2e3cb4baaad0b59a6d9d9dd9de9edb8d4535fd4f08ce5b8bc1c46a60495a985b9936b43db76ae31cf55cc1f0d0204884fbd879042274ae805be2', '+91 9822334455', 'provider');

-- 2. Insert Provider Profiles
INSERT INTO providers (id, user_id, category, description, experience_years, address, latitude, longitude, availability, verified) VALUES
(1, 2, 'Electrician', 'Expert domestic and industrial electrical wiring, MCB replacements, LED setups, short-circuit diagnostics, and appliance fitting.', 8, 'Station Road, Miraj', 16.8222, 74.6468, 'Available', 1),
(2, 3, 'Plumber', 'Specialists in pipe leak repairs, sanitary installations, water tank cleaning, pump fitting, and bathroom fittings.', 10, 'Vishrambag, Sangli', 16.8524, 74.5815, 'Available', 1),
(3, 4, 'Home Cleaning', 'Deep home cleaning, sofa & carpet shampooing, kitchen degreasing, and post-renovation cleaning services.', 5, 'Rajarampuri, Kolhapur', 16.6913, 74.2449, 'Available', 1),
(4, 5, 'AC Repair', 'Prompt AC servicing, gas refilling, copper piping, installation, and inverter board repair for all major brands.', 6, 'Kupwad Road, Miraj', 16.8300, 74.6300, 'Available', 1),
(5, 6, 'Carpenter', 'Custom wooden furniture crafting, modular kitchen setup, door lock fitting, hinge repair, and wardrobe modifications.', 12, 'Kothrud, Pune', 18.5074, 73.8077, 'Available', 1),
(6, 7, 'Mechanic', 'Doorstep two-wheeler and four-wheeler breakdown assistance, oil change, battery jumpstart, and brake tuning.', 7, 'Gaon Bhag, Sangli', 16.8600, 74.5600, 'Available', 1),
(7, 10, 'Painter', 'Interior wall painting, texture finish, waterproof coating, exterior house painting, and putty application.', 9, 'Baner, Pune', 18.5590, 73.7868, 'Available', 0);

-- 3. Insert Sample Bookings
INSERT INTO bookings (id, customer_id, provider_id, service_date, message, status) VALUES
(1, 8, 1, CURRENT_DATE + INTERVAL 1 DAY, 'Need urgent replacement of main DB switchboard and bedroom light installation.', 'Accepted'),
(2, 8, 2, CURRENT_DATE - INTERVAL 2 DAY, 'Water pipe leakage under kitchen sink needing urgent repair.', 'Completed'),
(3, 9, 3, CURRENT_DATE + INTERVAL 3 DAY, 'Full 3BHK deep cleaning request before upcoming family function.', 'Pending'),
(4, 9, 4, CURRENT_DATE - INTERVAL 5 DAY, 'Split AC cooling issue and filter cleaning service required.', 'Completed'),
(5, 8, 5, CURRENT_DATE + INTERVAL 2 DAY, 'Main wooden door lock alignment and cabinet door repair.', 'In Progress');

-- 4. Insert Reviews
INSERT INTO reviews (id, customer_id, provider_id, rating, comment) VALUES
(1, 8, 2, 5, 'Shree Plumbing arrived promptly and resolved the kitchen leak in under an hour. Very clean and professional work!'),
(2, 9, 4, 5, 'CoolTech AC service was excellent. Honest pricing, thorough gas refill, and cooling works like brand new.'),
(3, 8, 1, 5, 'Rahul is an exceptionally skilled electrician. Quick diagnosis and safe installation.'),
(4, 9, 3, 4, 'Very thorough cleaning process! Left our home spotless.');

-- 5. Insert Sample Notifications
INSERT INTO notifications (id, user_id, message, is_read) VALUES
(1, 8, 'Your booking request with Shree Plumbing Solutions has been completed.', 0),
(2, 2, 'New booking request received from Rajesh Deshmukh for tomorrow.', 0),
(3, 8, 'Your booking request with Rahul Electric Services was ACCEPTED.', 1);
