CREATE DATABASE IF NOT EXISTS reqtestautoagent 
  DEFAULT CHARACTER SET utf8mb4 
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE reqtestautoagent;

DROP TABLE IF EXISTS users;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id VARCHAR(50) NOT NULL UNIQUE,
  username VARCHAR(32) NOT NULL UNIQUE,
  email VARCHAR(255) UNIQUE,
  phone VARCHAR(20),
  password_hash VARCHAR(255) NOT NULL,
  nickname VARCHAR(100),
  real_name VARCHAR(100),
  department VARCHAR(100),
  role VARCHAR(50) DEFAULT 'user',
  is_active BOOLEAN DEFAULT TRUE,
  is_locked BOOLEAN DEFAULT FALSE,
  failed_login_attempts INT DEFAULT 0,
  lock_time DATETIME,
  last_login_at DATETIME,
  last_login_ip VARCHAR(50),
  is_deleted BOOLEAN DEFAULT FALSE,
  deleted_at DATETIME,
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX ix_users_username (username),
  INDEX ix_users_email (email),
  INDEX ix_users_phone (phone),
  INDEX ix_users_is_active (is_active),
  INDEX ix_users_is_locked (is_locked),
  INDEX ix_users_is_deleted (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

DROP TABLE IF EXISTS login_logs;

CREATE TABLE login_logs (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id VARCHAR(50) NOT NULL,
  username VARCHAR(100) NOT NULL,
  ip_address VARCHAR(50),
  user_agent VARCHAR(500),
  status VARCHAR(20) NOT NULL,
  error_message VARCHAR(500),
  login_at DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_login_logs_user_id (user_id),
  INDEX ix_login_logs_username (username),
  INDEX ix_login_logs_status (status),
  INDEX ix_login_logs_login_at (login_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

SELECT 'Database initialized successfully' AS result;