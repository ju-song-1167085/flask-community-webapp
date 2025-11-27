-- Create database
DROP DATABASE IF EXISTS eventbridge;
CREATE DATABASE eventbridge CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE eventbridge;

-- =============================================
-- Table 1: users
-- =============================================
CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    email VARCHAR(100) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(50) NOT NULL,
    last_name VARCHAR(50) NOT NULL,
    location VARCHAR(100) NOT NULL,
    role ENUM('participant', 'volunteer', 'admin') NOT NULL DEFAULT 'participant',
    status ENUM('active', 'banned') NOT NULL DEFAULT 'active',
    user_image VARCHAR(255) NULL,
    biography TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted_at DATETIME NULL,
    ban_reason VARCHAR(255) DEFAULT NULL,
    INDEX idx_username (username),
    INDEX idx_email (email),
    INDEX idx_role (role)
);

-- =============================================
-- Table 2: events
-- =============================================
CREATE TABLE events (
    event_id INT AUTO_INCREMENT PRIMARY KEY,
    event_title VARCHAR(200) NOT NULL,
    event_description TEXT NOT NULL,
    event_type ENUM('5km Run', '10km Walk', 'Cycling', 'Park Walk', 'Fun Run') NOT NULL,
    event_location VARCHAR(200) NOT NULL,
    event_date DATE NOT NULL,
    event_time TIME NOT NULL,
    max_participants INT NOT NULL DEFAULT 100,
    status ENUM('scheduled', 'cancelled', 'completed') NOT NULL DEFAULT 'scheduled',
    event_photo_path VARCHAR(255) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted_at DATETIME NULL,
    
    INDEX idx_event_date (event_date),
    INDEX idx_event_type (event_type),
    INDEX idx_status (status)
);

-- =============================================
-- Table 3: event_participants
-- =============================================
CREATE TABLE event_participants (
    participation_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    user_id INT NOT NULL,
    event_rank INT NULL,
    registration_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status ENUM('registered', 'attended', 'cancelled') NOT NULL DEFAULT 'registered',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE KEY unique_user_event (user_id, event_id),
    INDEX idx_event_id (event_id),
    INDEX idx_user_id (user_id)
);

-- =============================================
-- Table 4: event_volunteer_roles
-- =============================================
CREATE TABLE event_volunteer_roles (
    event_role_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    role_name VARCHAR(100) NOT NULL,
    role_description TEXT NOT NULL,
    required_count INT NOT NULL DEFAULT 1,
    current_count INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    INDEX idx_event_id (event_id),
    INDEX idx_role_name (role_name)
);

-- =============================================
-- Table 5: event_volunteers
-- =============================================
CREATE TABLE event_volunteers (
    volunteer_assignment_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    user_id INT NOT NULL,
    event_role_id INT NOT NULL,
    volunteer_number INT NOT NULL DEFAULT 1,
    status ENUM('applied', 'confirmed', 'attended', 'cancelled') NOT NULL DEFAULT 'applied',
    application_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted_at DATETIME NULL,
    
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY (event_role_id) REFERENCES event_volunteer_roles(event_role_id) ON DELETE CASCADE,
    UNIQUE KEY unique_user_event_role (user_id, event_id, event_role_id),
    INDEX idx_event_id (event_id),
    INDEX idx_user_id (user_id),
    INDEX idx_event_role_id (event_role_id)
);

-- =============================================
-- Table 6: race_results
-- =============================================
CREATE TABLE race_results (
    race_result_id INT AUTO_INCREMENT PRIMARY KEY,
    event_id INT NOT NULL,
    participation_id INT NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME NOT NULL,
    finish_time TIME GENERATED ALWAYS AS (TIMEDIFF(end_time, start_time)) STORED,
    race_rank INT NOT NULL,
    source VARCHAR(255) NOT NULL DEFAULT 'manual_upload',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted_at DATETIME NULL,
    
    FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
    FOREIGN KEY (participation_id) REFERENCES event_participants(participation_id) ON DELETE CASCADE,
    UNIQUE KEY unique_event_participation (event_id, participation_id),
    INDEX idx_event_id (event_id),
    INDEX idx_participation_id (participation_id),
    INDEX idx_race_rank (race_rank)
);

SELECT 'eventbridge database created successfully - 6 tables (no triggers)!' AS message;
SELECT 'Note: Event capacity and volunteer count validation will be handled in Flask application' AS validation_note;