# S3 Uploads Table Migration

## Overview
This migration creates the `s3_uploads` table for tracking S3 file uploads in Phoenix using SQLAlchemy/Alembic.

## Migration Details

### File Location
`app/db/migrations/versions/2025_09_04_1603_create_s3_uploads_table.py`

### Revision Info
- **Revision ID**: c3f52db314c0
- **Revises**: add_completion_fields
- **Created**: 2025-09-04

## Table Structure

### Columns
| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| id | INTEGER | NO | Primary key, auto-increment |
| filename | VARCHAR(255) | NO | Name of the file |
| s3_path | VARCHAR(500) | NO | Full S3 path to the file |
| file_type | VARCHAR(50) | YES | Type of file (signature, document, etc.) |
| application_id | VARCHAR(50) | YES | Associated application ID |
| quote_id | VARCHAR(50) | YES | Associated quote ID |
| entity_type | VARCHAR(50) | YES | Type of entity (application, quote, etc.) |
| entity_id | VARCHAR(50) | YES | Entity identifier |
| uploaded_at | DATETIME | YES | Timestamp of upload (default: current_timestamp) |
| uploaded_by | VARCHAR(255) | YES | User who uploaded the file |
| meta_data | JSON | YES | Additional metadata (renamed from 'metadata' to avoid SQLAlchemy conflict) |

### Indexes
- `idx_filename` on (filename)
- `idx_s3_path` on (s3_path)
- `idx_application_id` on (application_id)
- `idx_quote_id` on (quote_id)
- `idx_uploaded_at` on (uploaded_at)

## Migration Features

### Idempotent Operations
The migration includes checks to handle cases where the table already exists:
- `upgrade()`: Checks if table exists before creating
- `downgrade()`: Checks if table exists before dropping

This prevents errors if the table was manually created using SQL scripts.

## Running the Migration

### Apply Migration
```bash
# Navigate to Phoenix directory
cd /Users/mukesh/Projects/Personal/pavo/phoenix

# Run migration
pipenv run alembic upgrade head
```

### Verify Migration
```bash
# Check current migration status
pipenv run alembic current

# Test with the verification script
pipenv run python test_s3_uploads_migration.py
```

### Rollback if Needed
```bash
# Rollback last migration
pipenv run alembic downgrade -1
```

## Related Files

### SQLAlchemy Model
`app/models/s3_upload.py` - Defines the S3Upload model

### Service Layer
`app/services/s3_tracking_service.py` - Handles tracking operations

### API Endpoints
`app/api/v1/routes/files.py` - REST endpoints for file operations

## Integration with Portal-API

Portal-API uses this table through the Phoenix API to:
1. Track uploaded files with their S3 paths
2. Resolve file paths for downloads
3. Generate presigned URLs

### Dual-Table Strategy
- **s3_uploads**: Used for signatures, signed PFAs, and files without application context
- **application_files**: Used for regular documents with application context

## Notes

### Why meta_data instead of metadata?
SQLAlchemy reserves the attribute name 'metadata' for internal use. Using 'metadata' as a column name causes:
```
sqlalchemy.exc.InvalidRequestError: Attribute name 'metadata' is reserved
```

Hence, we use 'meta_data' as the column name.

### Table Engine
- Engine: InnoDB (for transaction support)
- Charset: utf8mb4
- Collation: utf8mb4_unicode_ci (for proper Unicode support)

## Testing

The migration has been tested and verified:
- ✅ Table structure matches requirements
- ✅ All indexes are created correctly
- ✅ Handles existing table gracefully
- ✅ Integration with Portal-API works correctly