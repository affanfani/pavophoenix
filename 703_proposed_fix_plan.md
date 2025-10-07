# Fix FinancePro API Errors - Provider Filtering Issue

## Root Cause Analysis

**The Issue**: The `get_all_account_numbers()` method in `app/services/rpa_job.py:276-317` is returning account numbers from ALL providers in the database, including ones that don't use FinancePro API (like Input1, FirstLink).

**Current Behavior**: 
- Cron job calls `/rpa/accounts` endpoint
- Returns accounts from ALL providers: Stetson, Agile, Capital, **Input1, Siuprem, FirstLink**
- Tries to call FinancePro API for ALL these accounts
- Input1 and FirstLink accounts fail with 401/403 errors because they don't exist in FinancePro

**Expected Behavior**:
- Only return accounts from FinancePro-integrated providers: **Stetson, Agile, Capital, Siuprem**

## Solution

### 1. Filter Providers in `get_all_account_numbers()` Method

**File**: `app/services/rpa_job.py:276-317`

**Current Code** (lines 279-284):
```python
account_records = (
    self.db.query(Quote.external_identifiers, Provider.short_name)
    .join(Provider, Quote.provider_uid == Provider.provider_uid)  
    .filter(Quote.external_identifiers.isnot(None))
    .all()
)
```

**Fix**: Add provider filtering:
```python
# Import Constants at the top
from app.utils.constants import Constants

# Add provider filter to the query
financepro_providers = [
    Constants.PROVIDER_STETSON,
    Constants.PROVIDER_AGILE, 
    Constants.PROVIDER_CAPITAL,
    Constants.PROVIDER_SIUPREM
]

account_records = (
    self.db.query(Quote.external_identifiers, Provider.short_name)
    .join(Provider, Quote.provider_uid == Provider.provider_uid)  
    .filter(
        Quote.external_identifiers.isnot(None),
        Provider.provider_uid.in_(financepro_providers)  # Add this filter
    )
    .all()
)
```

### 2. Expected Outcome

After this fix:
- ✅ Only accounts from Stetson, Agile, Capital, and Siuprem will be processed
- ✅ Input1 and FirstLink accounts will be excluded
- ✅ 401/403 errors for non-FinancePro accounts will disappear
- ✅ JSON parsing errors will likely decrease (were probably caused by error pages)

### 3. Additional Improvements (Optional)

**Better Error Handling**: Add provider validation in the `rpa_account_job` endpoint to catch any remaining issues.

**Logging**: Add debug logs to show which providers are being filtered.

This is a simple but critical fix that will eliminate the majority of the FinancePro API errors you're seeing.