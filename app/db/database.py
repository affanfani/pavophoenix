from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from contextlib import contextmanager
from app.utils.exceptions import InternalException

from app.db.query import SoftDeleteQuery

from dotenv import load_dotenv
import os

load_dotenv()

DATABASE_URL = f"mysql+mysqldb://{os.environ.get('DB_USER')}:{os.environ.get('DB_PASS')}@{os.environ.get('DB_HOST')}:{os.environ.get('DB_PORT')}/{os.environ.get('DB_NAME')}"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, query_cls=SoftDeleteQuery)

# without the context manager which is used for Dependency Injection on routes
def session_scope():
    """Provide a transactional scope around a series of operations."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    #except Exception as e:
    #    session.rollback()
    #    print(f"Error during database operation: {e}")
        #raise
    finally:
        session.close()

# this one can be used anywhere else
@contextmanager
def session_scope_context():
    """Provide a transactional scope around a series of operations."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        print(f"Error during database operation: {e}")
        raise
    finally:
        session.close()