CREATE DATABASE IF NOT EXISTS caregrid;
USE caregrid;

-- Hospitals Table 
CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) NOT NULL,
    city VARCHAR(100) NOT NULL,
    address TEXT NOT NULL,
    phone VARCHAR(25) NOT NULL,
    ambulance_phone VARCHAR(25) NOT NULL,
    email VARCHAR(120) NOT NULL,
    established_year INT NOT NULL,
    specialties VARCHAR(255) NOT NULL,
    description TEXT
);

-- 2. Doctors Table
CREATE TABLE IF NOT EXISTS doctors (
    doctor_id INT AUTO_INCREMENT PRIMARY KEY,
    hospital_id INT NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    specialty VARCHAR(100) NOT NULL,
    specialty_about TEXT NOT NULL,
    working_days VARCHAR(120) NOT NULL,
    hospital_exp_years INT NOT NULL,
    total_exp_years INT NOT NULL,
    login_id VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id) ON DELETE CASCADE
);

-- 3. Hospital Staff Table
CREATE TABLE IF NOT EXISTS hospital_staff (
    staff_id INT AUTO_INCREMENT PRIMARY KEY,
    hospital_id INT NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    login_id VARCHAR(80) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id) ON DELETE CASCADE
);

-- 4. Patients Table
CREATE TABLE IF NOT EXISTS patients (
    patient_id INT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    date_of_birth DATE NOT NULL,
    gender VARCHAR(20) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    email VARCHAR(120),
    city VARCHAR(100) NOT NULL,
    govt_id_no VARCHAR(30),
    current_address TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Hospital Resources Table 
CREATE TABLE IF NOT EXISTS resources (
    resource_id INT AUTO_INCREMENT PRIMARY KEY,
    hospital_id INT NOT NULL,
    resource_name VARCHAR(100) NOT NULL,
    total_quantity INT NOT NULL DEFAULT 0,
    available_quantity INT NOT NULL DEFAULT 0,
    price DECIMAL(10,2) NOT NULL DEFAULT 1500.00,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id) ON DELETE CASCADE,
    UNIQUE KEY unique_hospital_resource (hospital_id, resource_name)
);

--
SET @has_price := (
    SELECT COUNT(*) FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'resources' AND COLUMN_NAME = 'price'
);
SET @add_price_sql := IF(
    @has_price = 0,
    'ALTER TABLE resources ADD COLUMN price DECIMAL(10,2) NOT NULL DEFAULT 1500.00',
    'SELECT 1'
);
PREPARE stmt_price FROM @add_price_sql;
EXECUTE stmt_price;
DEALLOCATE PREPARE stmt_price;

-- 6. Appointments & Emergency Requests Table
CREATE TABLE IF NOT EXISTS appointments (
    appointment_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT NOT NULL,
    hospital_id INT NOT NULL,
    doctor_id INT NULL,
    concern TEXT NOT NULL,
    request_type ENUM('APPOINTMENT', 'EMERGENCY') NOT NULL DEFAULT 'APPOINTMENT',
    status ENUM('PENDING', 'CONFIRMED', 'COMPLETED', 'CANCELLED') NOT NULL DEFAULT 'PENDING',
    patient_contact VARCHAR(20),
    patient_email VARCHAR(120),
    govt_id_no VARCHAR(30),
    current_address TEXT,
    payment_mode ENUM('ONLINE_PAID', 'PAY_ON_DESK', 'EMERGENCY_FREE') NOT NULL DEFAULT 'PAY_ON_DESK',
    scheduled_time VARCHAR(50) NULL,
    requested_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES doctors(doctor_id) ON DELETE SET NULL
);

-- 7. Resource Bookings Table
CREATE TABLE IF NOT EXISTS resource_bookings (
    booking_id INT AUTO_INCREMENT PRIMARY KEY,
    patient_id INT NOT NULL,
    hospital_id INT NOT NULL,
    resource_id INT NOT NULL,
    resource_name VARCHAR(100) NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    unit_price DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    total_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    patient_name VARCHAR(150) NOT NULL,
    patient_contact VARCHAR(40) NOT NULL,
    govt_id_no VARCHAR(60) NOT NULL,
    current_address VARCHAR(255) NOT NULL,
    concern VARCHAR(255) DEFAULT 'Emergency resource admission',
    payment_mode VARCHAR(30) DEFAULT 'PAY_ON_DESK',
    status VARCHAR(30) DEFAULT 'RESERVED_DESK',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES patients(patient_id) ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(hospital_id) ON DELETE CASCADE,
    FOREIGN KEY (resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE
);

--
INSERT IGNORE INTO resources (hospital_id, resource_name, total_quantity, available_quantity, price)
SELECT
    h.hospital_id,
    r.resource_name,
    GREATEST(2, r.base_total + ((h.hospital_id * r.step_val) % 7) - 2) AS total_quantity,
    GREATEST(1, r.base_avail + ((h.hospital_id + r.idx) % 4)) AS available_quantity,
    ROUND(r.base_price + ((h.hospital_id * 175) % 900) + (r.idx * 50), 0) AS price
FROM hospitals h
CROSS JOIN (
    SELECT 1 AS idx, 'General Bed'      AS resource_name, 70 AS base_total, 26 AS base_avail, 1800 AS base_price, 3 AS step_val
    UNION ALL SELECT 2,  'ICU Bed',          16, 4, 8500, 2
    UNION ALL SELECT 3,  'Emergency Bed',    20, 7, 3200, 2
    UNION ALL SELECT 4,  'NICU Bed',         12, 3, 9200, 2
    UNION ALL SELECT 5,  'Ventilator',       10, 3, 6500, 1
    UNION ALL SELECT 6,  'Dialysis Machine',  8, 3, 2800, 1
    UNION ALL SELECT 7,  'MRI Machine',       3, 1, 6800, 1
    UNION ALL SELECT 8,  'CT Scan Machine',   4, 2, 4200, 1
    UNION ALL SELECT 9,  'X-ray Machine',     6, 3, 750,  1
    UNION ALL SELECT 10, 'Isolation Bed',    14, 5, 4500, 2
) r
WHERE NOT EXISTS (SELECT 1 FROM resources)
ORDER BY h.hospital_id ASC, r.idx ASC;
