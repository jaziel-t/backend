import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

# 本地开发默认用 SQLite，部署到云端时填 DATABASE_URL 就会切到 Supabase
# 去掉首尾空白和可能包裹的引号：Railway 里粘贴时容易带上换行符，
# 否则 psycopg2 会把换行当成数据库名的一部分，报 database "postgres\n" does not exist
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./progress.db").strip().strip('"').strip("'").strip()

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
