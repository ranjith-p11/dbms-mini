-- Create database
CREATE DATABASE IF NOT EXISTS hostel_db;
USE hostel_db;

-- 1. Students Table (Entity)
CREATE TABLE IF NOT EXISTS students (
    student_id VARCHAR(20) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    department VARCHAR(100),
    year INT,
    phone VARCHAR(20)
);

-- 2. Rooms Table (Entity)

CREATE TABLE IF NOT EXISTS rooms (
    room_id INT AUTO_INCREMENT PRIMARY KEY,
    room_number VARCHAR(10) UNIQUE NOT NULL,
    capacity INT NOT NULL DEFAULT 2
);

-- 3. Allocation Table 
CREATE TABLE IF NOT EXISTS allocation (
    alloc_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(20) NOT NULL,
    room_id INT NOT NULL,
    date_allocated DATE DEFAULT CURRENT_DATE,
    
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (room_id) REFERENCES rooms(room_id) ON DELETE CASCADE
);

-- 4. Complaints Table 
CREATE TABLE IF NOT EXISTS complaints (
    complaint_id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(20) NOT NULL,
    issue TEXT NOT NULL,
    status ENUM('Pending', 'Resolved') DEFAULT 'Pending',
    date_raised TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- Insert sample rooms 
INSERT IGNORE INTO rooms (room_number, capacity) VALUES 
('101', 2),
('102', 2),
('103', 3),
('201', 2),
('202', 4);