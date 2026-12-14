-- ServiceSphere payment tracking migration. Back up local_service_finder first.
USE local_service_finder;

-- Fixed agreed amount snapshot for each booking (INR). Existing bookings use
-- the current default estimate until the customer/provider agrees a final quote.
SET @has_agreed_amount := (SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME='bookings' AND COLUMN_NAME='agreed_amount');
SET @sql := IF(@has_agreed_amount=0, 'ALTER TABLE bookings ADD COLUMN agreed_amount DECIMAL(10,2) NOT NULL DEFAULT 499.00', 'SELECT 1');
PREPARE stmt FROM @sql; EXECUTE stmt; DEALLOCATE PREPARE stmt;

CREATE TABLE IF NOT EXISTS payments (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  booking_id INT NOT NULL,
  customer_id INT NOT NULL,
  provider_id INT NOT NULL,
  amount_paise INT NOT NULL,
  currency CHAR(3) NOT NULL DEFAULT 'INR',
  gateway VARCHAR(30) NOT NULL DEFAULT 'razorpay',
  gateway_order_id VARCHAR(100) NULL UNIQUE,
  gateway_payment_id VARCHAR(100) NULL UNIQUE,
  status ENUM('created','verification_pending','paid','failed') NOT NULL DEFAULT 'created',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_payments_booking (booking_id),
  INDEX idx_payments_customer (customer_id),
  CONSTRAINT fk_payments_booking FOREIGN KEY (booking_id) REFERENCES bookings(id) ON DELETE CASCADE,
  CONSTRAINT fk_payments_customer FOREIGN KEY (customer_id) REFERENCES users(id) ON DELETE CASCADE,
  CONSTRAINT fk_payments_provider FOREIGN KEY (provider_id) REFERENCES providers(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
