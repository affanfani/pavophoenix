-- Migration to create s3_uploads table for tracking S3 file uploads
-- This table has no constraints to allow tracking any type of file
-- Date: 2025-09-03

CREATE TABLE IF NOT EXISTS s3_uploads (
    id INT AUTO_INCREMENT PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    s3_path VARCHAR(500) NOT NULL,
    file_type VARCHAR(50),
    application_id VARCHAR(50),
    quote_id VARCHAR(50),
    entity_type VARCHAR(50),
    entity_id VARCHAR(50),
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    uploaded_by VARCHAR(255),
    meta_data JSON,
    
    -- Indexes for common queries
    INDEX idx_filename (filename),
    INDEX idx_s3_path (s3_path),
    INDEX idx_application_id (application_id),
    INDEX idx_quote_id (quote_id),
    INDEX idx_uploaded_at (uploaded_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Add comment to table
ALTER TABLE s3_uploads COMMENT = 'Tracks all files uploaded to S3 with their organized paths';