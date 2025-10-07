# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is the PAVO API Suite (Phoenix) - a FastAPI-based insurance platform API that manages applications, policies, payments, and integrations with various insurance providers and payment processors.

## Key Technologies

- **Framework**: FastAPI v0.109.2
- **Python**: 3.12
- **ORM**: SQLAlchemy v2.0.27 with Alembic migrations
- **Database**: MySQL/MariaDB
- **Server**: Uvicorn ASGI
- **Testing**: pytest with async support

## Essential Development Commands

### Local Development Setup
```bash
# Create and activate virtual environment
virtualenv -p python3.12 venv
source .env
source ./venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start development server
uvicorn main:app --reload --port 8001
```

### Database Management
```bash
# Create new migration
alembic revision --autogenerate -m "migration description"

# Apply migrations
alembic upgrade head

# Check for migration conflicts
alembic heads

# Rollback last migration
alembic downgrade -1

# Run all seeders
python3 -m app.db.seeders.seeder_cli seed_all

# Run specific seeder
python3 -m app.db.seeders.seeder_cli seedpartners
```

### Testing
```bash
# Run all tests
pytest

# Run specific test file
pytest tests/test_oauth.py

# Run tests with verbose output
pytest -v

# CI/CD runs tests from app directory
cd app && pytest
```

## Architecture Overview

### Directory Structure
- **`app/api/`**: API routes organized by version (v1)
  - Each entity has its own route file (application, carrier, policy, etc.)
  - OAuth token handling in `oauth.py`
  
- **`app/models/`**: SQLAlchemy ORM models
  - All models require `deleted_at` column for soft deletes
  - Foreign keys must be explicitly named (max 64 chars)
  - Primary keys should not have `unique=True` constraint
  
- **`app/services/`**: Business logic layer
  - Provider integrations: easy2quote, financepro, firstlink, pbs
  - Payment integrations: epay, firstlink, oneinc
  - Each service handles specific business operations
  
- **`app/repository/`**: Data access layer implementing repository pattern
  
- **`app/schemas/`**: Pydantic schemas for request/response validation

### Design Patterns
1. **Repository Pattern**: Separates data access from business logic
2. **Service Layer**: Business logic isolated from routes
3. **Soft Deletes**: All records have `deleted_at` field instead of hard deletion
4. **Middleware**: Custom logging and OAuth authentication

### Key Integration Points
- **Payment Gateways**: ePay, FirstLink, OneInc
- **Insurance Providers**: Easy2Quote, FinancePro, FirstLink, PBS
- **External Services**: AWS (S3, SES), Slack notifications
- **Authentication**: OAuth-based token validation

## Database Conventions

1. All models must include:
   - `deleted_at` column for soft deletes
   - Proper foreign key naming (max 64 characters)
   - No `unique=True` on primary keys

2. Migrations:
   - Always use `alembic revision --autogenerate`
   - Check for multiple heads before applying
   - Test rollback capability

3. Seeders:
   - Use Typer CLI for seeder commands
   - Located in `app/db/seeders/`

## Environment Variables

Required database configuration:
- `DB_HOST`
- `DB_PORT` 
- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`

Additional configurations loaded from `.env` file.

## Testing Guidelines

- Tests use in-memory SQLite database
- Async test support via pytest-asyncio
- Mock external services using pytest-mock
- Test fixtures in `tests/conftest.py`

## Important Notes

1. **No linting configuration** currently exists - consider adding ruff/black
2. **Dependency management** uses requirements.txt (not Pipfile despite its presence)
3. **Docker deployment** runs migrations automatically in production
4. **API versioning** is handled through route prefixes (`/api/v1/`)
5. **All API responses** should follow the schema patterns in `app/schemas/`