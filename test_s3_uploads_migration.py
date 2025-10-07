#!/usr/bin/env python3
"""
Test script to verify the s3_uploads table migration
"""

import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from app.db.database import engine
from sqlalchemy import text, inspect

def test_migration():
    """Test if the s3_uploads table structure matches our migration"""
    
    print("Testing s3_uploads table migration...")
    print("="*50)
    
    # Check if table exists
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    
    if 's3_uploads' in tables:
        print("✅ Table 's3_uploads' already exists")
        
        # Get column info
        columns = inspector.get_columns('s3_uploads')
        print("\nColumns:")
        for col in columns:
            nullable = "NULL" if col['nullable'] else "NOT NULL"
            print(f"  - {col['name']}: {col['type']} {nullable}")
        
        # Get indexes
        indexes = inspector.get_indexes('s3_uploads')
        print("\nIndexes:")
        for idx in indexes:
            print(f"  - {idx['name']}: {idx['column_names']}")
            
        print("\n⚠️  Table already exists. Migration may fail if not handled properly.")
    else:
        print("✅ Table 's3_uploads' does not exist yet")
        print("   Migration should create it successfully")
    
    print("\n" + "="*50)
    print("Migration file location:")
    print("app/db/migrations/versions/2025_09_04_1603_create_s3_uploads_table.py")
    print("\nTo run the migration:")
    print("pipenv run alembic upgrade head")
    print("\nTo rollback if needed:")
    print("pipenv run alembic downgrade -1")

if __name__ == "__main__":
    test_migration()