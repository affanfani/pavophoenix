-- Migration to rename metadata column to meta_data
-- This fixes SQLAlchemy reserved attribute conflict
-- Date: 2025-09-03

ALTER TABLE s3_uploads 
CHANGE COLUMN metadata meta_data JSON DEFAULT NULL;

-- Verify the change
-- DESCRIBE s3_uploads;