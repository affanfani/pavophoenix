#!/usr/bin/env python3
"""
Script to fix the alembic_version table by updating it to a known good revision.
This resolves the "Can't locate revision identified by '151f4d134e15'" error.
"""

import os
import sys
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Get database connection details
DB_HOST = os.getenv('DB_HOST')
DB_PORT = os.getenv('DB_PORT', '3306')
DB_USER = os.getenv('DB_USER')
DB_PASSWORD = os.getenv('DB_PASSWORD')
DB_NAME = os.getenv('DB_NAME')

if not all([DB_HOST, DB_USER, DB_PASSWORD, DB_NAME]):
    print("Error: Missing database connection details in .env file")
    sys.exit(1)

# Create database URL
DATABASE_URL = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

try:
    # Create engine and connect
    engine = create_engine(DATABASE_URL)

    with engine.connect() as conn:
        # Check current version
        result = conn.execute(text("SELECT version_num FROM alembic_version"))
        current_version = result.fetchone()

        if current_version:
            print(f"Current alembic version: {current_version[0]}")

            if current_version[0] == '151f4d134e15':
                print("Found phantom revision 151f4d134e15")
                print("Updating to 'add_completion_fields'...")

                # Update to known good revision
                conn.execute(text("UPDATE alembic_version SET version_num = 'add_completion_fields'"))
                conn.commit()

                print("✅ Successfully updated alembic_version table")
                print("You can now run: alembic upgrade head")
            else:
                print(f"Version is not the problematic one. Current: {current_version[0]}")
        else:
            print("No version found in alembic_version table")
            print("Inserting 'add_completion_fields'...")

            conn.execute(text("INSERT INTO alembic_version (version_num) VALUES ('add_completion_fields')"))
            conn.commit()

            print("✅ Successfully set alembic_version")

except Exception as e:
    print(f"Error: {e}")
    sys.exit(1)