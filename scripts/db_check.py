import os
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from dotenv import load_dotenv


def build_database_url() -> str:
    load_dotenv()

    db_name = os.getenv("POSTGRES_DB")
    db_user = os.getenv("POSTGRES_USER")
    db_password = os.getenv("POSTGRES_PASSWORD")
    db_port = os.getenv("POSTGRES_PORT", "5433")

    missing_vars = [
        name
        for name, value in {
            "POSTGRES_DB": db_name,
            "POSTGRES_USER": db_user,
            "POSTGRES_PASSWORD": db_password,
            "POSTGRES_PORT": db_port,
        }.items()
        if not value
    ]

    if missing_vars:
        raise RuntimeError(f"Missing required environment variables: {', '.join(missing_vars)}")

    return f"postgresql+psycopg2://{db_user}:{db_password}@localhost:{db_port}/{db_name}"


def main() -> None:
    database_url = build_database_url()
    engine = create_engine(database_url, pool_pre_ping=True)

    try:
        with engine.connect() as connection:
            result = connection.execute(
                text(
                    """
                    SELECT
                        current_database() AS database_name,
                        current_user AS database_user,
                        version() AS postgres_version;
                    """
                )
            )

            row = result.mappings().one()

            print("Database connection successful.")
            print(f"Database: {row['database_name']}")
            print(f"User: {row['database_user']}")
            print(f"Version: {row['postgres_version']}")

    except SQLAlchemyError as exc:
        raise RuntimeError("Database connection failed.") from exc


if __name__ == "__main__":
    main()