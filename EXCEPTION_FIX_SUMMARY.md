# GeneralException HTTPStatus Error Fix

## Problem Summary
When accessing application dashboard, a `ValueError` occurred because `GeneralException` was being called incorrectly, passing the error message as the first parameter instead of using the `detail` parameter.

## Root Cause
```python
# INCORRECT - Causes ValueError
raise GeneralException(f"Failed to get quote details: {str(e)}")

# CORRECT - Works properly
raise GeneralException(detail=f"Failed to get quote details: {str(e)}")
```

## Files Fixed

### 1. `/app/services/providers/financepro_api.py`
- **Line 79**: Fixed `GeneralException` call - added `detail=` parameter
- **Line 137**: Fixed `GeneralException` call - added `detail=` parameter  
- **Line 144**: Fixed `GeneralException` call - added `detail=` parameter
- **Lines 178-187**: Enhanced error handling with proper HTTP status codes:
  - 401 → `UnauthorizedException`
  - 404 → `NotFoundException`
  - Others → `GeneralException` with proper status code

### 2. `/app/services/providers/financepro.py`
- **Line 673**: Fixed `GeneralException` call - added `detail=` parameter
- **Line 721**: Fixed `GeneralException` call - added `detail=` parameter

### 3. `/app/services/quote.py`
- **Line 401**: Fixed `GeneralException` call - added `detail=` parameter
- **Line 864**: Fixed `GeneralException` call - added `detail=` parameter
- **Line 871**: Fixed `GeneralException` call - added `detail=` parameter
- **Line 931**: Fixed `GeneralException` call - added `detail=` parameter
- **Line 942**: Fixed `GeneralException` call - added `detail=` parameter

## Test Results
✅ All exception tests passed:
- GeneralException with detail parameter works
- GeneralException with status_code and detail works
- UnauthorizedException works  
- NotFoundException works

## Impact
- **Before**: 401 Unauthorized from FinancePro API caused application crash with `ValueError`
- **After**: 401 errors are properly handled and returned as UnauthorizedException

## Commit Message Suggestion
```
Fix GeneralException constructor calls causing ValueError

- Fix incorrect GeneralException instantiation in 3 files (11 locations)
- Add proper HTTP error handling for FinancePro API responses
- Handle 401 Unauthorized and 404 Not Found with specific exceptions
- Prevents ValueError when HTTPStatus enum receives error message string

Fixes crash when FinancePro API returns 401 Unauthorized
```