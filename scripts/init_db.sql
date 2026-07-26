-- ==============================================
-- 用户认证数据库初始化脚本
-- 创建 users 和 login_logs 表
-- ==============================================

-- 创建数据库（如果不存在）
CREATE DATABASE IF NOT EXISTS reqtestautoagent 
  DEFAULT CHARACTER SET utf8mb4 
  DEFAULT COLLATE utf8mb4_unicode_ci;

USE reqtestautoagent;

-- ==============================================
-- 用户表
-- ==============================================
DROP TABLE IF EXISTS users;

CREATE TABLE users (
  id INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
  user_id VARCHAR(50) NOT NULL UNIQUE COMMENT '用户唯一标识（如 U-001）',
  username VARCHAR(32) NOT NULL UNIQUE COMMENT '用户名（登录用）',
  email VARCHAR(255) UNIQUE COMMENT '邮箱地址',
  phone VARCHAR(20) COMMENT '手机号',
  password_hash VARCHAR(255) NOT NULL COMMENT '密码哈希',
  nickname VARCHAR(100) COMMENT '昵称/显示名',
  real_name VARCHAR(100) COMMENT '真实姓名',
  department VARCHAR(100) COMMENT '部门',
  role VARCHAR(50) DEFAULT 'user' COMMENT '角色：admin/user/manager',
  is_active BOOLEAN DEFAULT TRUE COMMENT '是否启用',
  is_locked BOOLEAN DEFAULT FALSE COMMENT '是否锁定',
  failed_login_attempts INT DEFAULT 0 COMMENT '失败登录次数',
  lock_time DATETIME COMMENT '锁定时间',
  last_login_at DATETIME COMMENT '最后登录时间',
  last_login_ip VARCHAR(50) COMMENT '最后登录IP',
  is_deleted BOOLEAN DEFAULT FALSE COMMENT '是否软删除',
  deleted_at DATETIME COMMENT '删除时间',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  
  -- 索引
  INDEX ix_users_username (username),
  INDEX ix_users_email (email),
  INDEX ix_users_phone (phone),
  INDEX ix_users_is_active (is_active),
  INDEX ix_users_is_locked (is_locked),
  INDEX ix_users_is_deleted (is_deleted)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ==============================================
-- 登录日志表
-- ==============================================
DROP TABLE IF EXISTS login_logs;

CREATE TABLE login_logs (
  id INT AUTO_INCREMENT PRIMARY KEY COMMENT '主键ID',
  user_id VARCHAR(50) NOT NULL COMMENT '用户ID',
  username VARCHAR(100) NOT NULL COMMENT '登录用户名',
  ip_address VARCHAR(50) COMMENT '登录IP地址',
  user_agent VARCHAR(500) COMMENT '用户代理',
  status VARCHAR(20) NOT NULL COMMENT '登录状态：success/failed',
  error_message VARCHAR(500) COMMENT '错误信息',
  login_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '登录时间',
  
  -- 索引
  INDEX ix_login_logs_user_id (user_id),
  INDEX ix_login_logs_username (username),
  INDEX ix_login_logs_status (status),
  INDEX ix_login_logs_login_at (login_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='登录日志表';

-- ==============================================
-- 创建管理员用户（密码哈希示例，实际生产环境应使用安全方式生成）
-- ==============================================
-- INSERT INTO users (user_id, username, password_hash, role, is_active)
-- VALUES ('U-ADMIN-001', 'admin', '$2b$12$EixZaYbB.rK4fl8x2q7Meu6Q6D2V5fF5Q5Q5Q5Q5Q5Q5Q5Q5Q5Q', 'admin', TRUE);

-- ==============================================
-- 表结构说明
-- ==============================================
/*
用户表字段说明：
- id: 自增主键
- user_id: 用户唯一标识，用于业务逻辑
- username: 登录用户名，唯一
- email: 邮箱，唯一，可用于登录
- phone: 手机号，可用于登录和短信验证
- password_hash: bcrypt密码哈希
- nickname: 显示昵称
- real_name: 真实姓名（实名场景使用）
- department: 部门信息
- role: 角色权限
- is_active: 是否启用
- is_locked: 是否因多次登录失败被锁定
- failed_login_attempts: 失败登录次数计数
- lock_time: 锁定时间
- last_login_at: 最后登录时间
- last_login_ip: 最后登录IP
- is_deleted: 软删除标记
- created_at/updated_at: 时间戳
*/

SELECT '数据库初始化完成' AS result;
