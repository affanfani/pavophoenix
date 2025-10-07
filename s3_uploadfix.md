# S3 Upload Organization Bug Fix Plan

## Bug Analysis

I've identified the root cause of the S3 file organization issue. All files are being uploaded to the root of the S3 bucket because the upload code uses simple filenames without any folder structure.

### Current Issues:
1. **Quote PFAs** are uploaded as `pfa_{quote_uid}.pdf` directly to root (lines 479 & 563 in `app/services/quote.py`)
2. **Signed Finance Agreements** are referenced but their upload mechanism appears external 
3. The retrieval code in `app/utils/aws.py` already supports a folder structure (`SIGNED_PFA/{quote_id}/{filename}`) but only for backward compatibility
4. **Bucket Mismatch**: Different buckets used for upload (`FINANCE_AGREEMENTS_BUCKET`) vs retrieval (`AWS_ACCESS_S3_BUCKET`) - TO BE ADDRESSED SEPARATELY

## Proposed Fix

### 1. Update S3 Upload Structure
Create organized folder structure with date-based organization:
```
/{YYYY}/
  /{MM}/
    /PFA/
      /{quote_id}/
        pfa_{quote_uid}.pdf
    /SIGNED_PFA/
      /{quote_id}/
        FinanceAgreement_{quote_uid}_signed.pdf
    /DOCUMENTS/
      /{application_id}/
        {document_type}/
          {filename}
```

Example paths:
- `/2024/11/PFA/qt_abc123/pfa_qt_abc123.pdf`
- `/2024/11/SIGNED_PFA/qt_abc123/FinanceAgreement_qt_abc123_signed.pdf`
- `/2024/12/DOCUMENTS/app_456/drivers_license/license_front.jpg`

Benefits of date-based organization:
- **Performance**: Faster S3 LIST operations with fewer objects per prefix
- **Cost Management**: Easier lifecycle policies (archive old years to Glacier)
- **Operations**: Simplified bulk operations and maintenance by time period
- **Compliance**: Natural alignment with retention policies (e.g., 7-year retention)
- **Debugging**: Quick location of files from specific time periods

### 2. Code Changes Required

#### a) Create centralized S3 path generator in `app/utils/aws.py`
```python
from datetime import datetime

def generate_s3_key(file_type: str, file_name: str, entity_id: str = None, 
                    use_date_prefix: bool = True, upload_date: datetime = None) -> str:
    """
    Generate consistent S3 keys with date-based organization
    
    Args:
        file_type: Type of file ('pfa', 'signed_pfa', 'document')
        file_name: Name of the file
        entity_id: Quote ID, Application ID, etc.
        use_date_prefix: Whether to add year/month prefix (default True for new uploads)
        upload_date: Optional specific date to use (defaults to current UTC time)
    
    Returns:
        Formatted S3 key with date and folder structure
    """
    # Generate date prefix in UTC
    if use_date_prefix:
        date_to_use = upload_date if upload_date else datetime.utcnow()
        date_prefix = f"{date_to_use.year}/{date_to_use.month:02d}/"
    else:
        date_prefix = ""
    
    if file_type == 'pfa' and entity_id:
        return f"{date_prefix}PFA/{entity_id}/{file_name}"
    elif file_type == 'signed_pfa' and entity_id:
        return f"{date_prefix}SIGNED_PFA/{entity_id}/{file_name}"
    elif file_type == 'document' and entity_id:
        return f"{date_prefix}DOCUMENTS/{entity_id}/{file_name}"
    else:
        # Fallback with date prefix for unknown types
        return f"{date_prefix}{file_name}" if date_prefix else file_name
```

#### b) Update `app/services/quote.py`
- Line 479: Change from:
  ```python
  object_key = f'pfa_{quote_uid}.pdf'
  ```
  To:
  ```python
  from app.utils.aws import generate_s3_key
  object_key = generate_s3_key('pfa', f'pfa_{quote_uid}.pdf', quote_uid)
  ```

- Line 563: Apply same change:
  ```python
  from app.utils.aws import generate_s3_key
  key = generate_s3_key('pfa', f"pfa_{quote_uid}.pdf", quote_uid)
  ```

#### c) Update retrieval logic in `app/utils/aws.py`
Modify `generate_presigned_url` to check multiple paths:
1. Check new date-organized paths (current and recent months)
2. Check non-date organized paths
3. Check SIGNED_PFA path (already implemented)
4. Fall back to root for legacy files

```python
# For regular PFAs, check multiple possible paths
if 'pfa_' in object_name and not 'signed' in object_name:
    quote_id_match = re.search(r'qt_([a-zA-Z0-9]+)', object_name)
    if quote_id_match:
        quote_id = quote_id_match.group()
        
        # Try current and last 3 months for date-based paths
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        paths_to_check = []
        
        # Check last 3 months (most recent first)
        for months_back in range(4):
            check_date = now - timedelta(days=30 * months_back)
            date_prefix = f"{check_date.year}/{check_date.month:02d}/"
            paths_to_check.append(f"{date_prefix}PFA/{quote_id}/{object_name}")
        
        # Also check non-date path and root
        paths_to_check.append(f"PFA/{quote_id}/{object_name}")
        paths_to_check.append(object_name)
        
        # Find first existing path
        for path in paths_to_check:
            if check_file_exists(BUCKET_NAME, path):
                s3_path = path
                logger.info(f"Found file at: {path}")
                break
```

Note: For production, consider storing the full S3 path in the database to avoid checking multiple paths.

### 3. Backward Compatibility
- Keep existing root-level file checking as fallback
- No need to migrate existing files immediately
- New uploads use folder structure, old files remain accessible
- Add logging to track which path format is being used

### 4. Known Limitations (To Be Addressed Separately)
- **Bucket mismatch between upload and retrieval services**
- **Signed agreements upload mechanism (likely external)**
- **URL construction verification needed**
- **Database storage**: Consider storing full S3 path in database to avoid multiple path checks
- **Path discovery overhead**: Checking multiple date paths adds latency (mitigated by storing path)

### 5. Frontend Compatibility Considerations
- **Portal and Admin-Dashboard** applications consume these S3 files
- The retrieval logic MUST maintain backward compatibility to avoid breaking frontend access
- Frontend applications likely access files through:
  - Direct presigned URLs from the API
  - The `pfa_signed` field in application data
- The API's `generate_presigned_url` function handles the backward compatibility by:
  1. Checking new organized paths first
  2. Falling back to root-level files for existing data
- This ensures frontend applications continue working without any changes

### Implementation Steps:
1. Add `generate_s3_key` function to `app/utils/aws.py`
2. Import and use the function in `app/services/quote.py` (both locations)
3. Update `generate_presigned_url` to check organized paths for PFAs
4. Add comprehensive logging for path resolution
5. Test with new uploads
6. Verify backward compatibility with existing files

## Benefits
- **Organized file structure** in S3 with date-based hierarchy
- **Performance improvements** with fewer objects per S3 prefix
- **Cost optimization** through easier lifecycle policies and archival
- **Operational efficiency** for bulk operations by time period
- **Compliance-ready** structure aligning with retention requirements
- **Better debugging** with chronological organization
- **Scalability** to handle millions of files efficiently
- **Backward compatibility** maintained for all existing files
- **Zero downtime** deployment
- **Foundation for future improvements** like intelligent tiering