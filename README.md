# PAVO API Suite

This is the codebase for Pavo's API Suite

---
## Models / SQLAlchemy

For our Model definitions and ORM, we use SQLAlchemy.  

**ATTENTION**  
When you define a new Model, it ALWAYS needs to have a `deleted_at` column. If not, the ORM will fail.  

## Migrations / Alembic

For our migrations we are using Alembic.  They can be found in `app/db/migrations`  
Alembic is configured to automatically detect changes in the models and generate a migration for these changes.

### how to create a migration

Once you have made updates to one or more models, you can create a new migration file like this  
`alembic revision --autogenerate -m "name of the migration"`

This will generate a new migration file under `app/db/migrations/versions`, with the name `YYYY_MM_DD_HHMM_name_of_the_migration`

**BE CAREFUL**  
Always check your migration file to make sure there is no unwanted changes in it.  
Alembic is comparing all models with the actual current schema of your connected DB.  This can create times where unwanted changes show up.  
Clean up the migration file before you run the actual migration.  

### run the migration

To execute the migration, run the following command  
`alembic upgrade head`

If you want to downgrade, there are a couple of options  
`alembic downgrade -1` will revert the last migration  
`alembic downgrade ae1027a6acf` will revert back to a certain migration with specific revision code  

If you want to know all the revision codes for previous migrations, you can list the migration history  
`alembic history`
