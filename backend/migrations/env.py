# Import Alembic's migration context.
from alembic import context

# Import SQLAlchemy's database engine and connection pool utilities.
from sqlalchemy import create_engine, pool

# Import SQLModel to access application database metadata.
from sqlmodel import SQLModel

# Import our centralized application settings.
from backend.app.core.config import settings

# Import every application model so SQLModel registers all tables.
import backend.app.models


# Retrieve Alembic's configuration object.
config = context.config

# Tell Alembic which database structure to compare against PostgreSQL.
target_metadata = SQLModel.metadata


# Define how Alembic runs migrations without directly connecting to the database.
def run_migrations_offline() -> None:

    # Configure migration generation using the database connection URL.
    context.configure(
        # Provide the PostgreSQL connection URL.
        url=settings.DATABASE_URL,
        # Provide all registered SQLModel table definitions.
        target_metadata=target_metadata,
        # Render SQL values directly into generated SQL statements.
        literal_binds=True,
        # Use named parameters for SQL statements.
        dialect_opts={"paramstyle": "named"},
        # Detect changes to column data types.
        compare_type=True,
    )

    # Start a migration transaction.
    with context.begin_transaction():

        # Execute the migration operations.
        context.run_migrations()


# Define how Alembic runs migrations with a live database connection.
def run_migrations_online() -> None:

    # Create a synchronous SQLAlchemy engine using our Neon connection URL.
    connectable = create_engine(
        # Use the database URL from our application settings.
        settings.DATABASE_URL,
        # Avoid keeping unnecessary database connections open.
        poolclass=pool.NullPool,
    )

    # Open a connection to PostgreSQL.
    with connectable.connect() as connection:

        # Configure Alembic with the live database connection.
        context.configure(
            # Provide the active PostgreSQL connection.
            connection=connection,
            # Provide our registered SQLModel table definitions.
            target_metadata=target_metadata,
            # Detect changes to column data types.
            compare_type=True,
        )

        # Start a migration transaction.
        with context.begin_transaction():

            # Execute the migration operations.
            context.run_migrations()

    # Dispose of the engine after migration execution.
    connectable.dispose()


# Check whether Alembic is running without a live database connection.
if context.is_offline_mode():

    # Run the offline migration process.
    run_migrations_offline()

# Otherwise, use a live database connection.
else:

    # Run the online migration process.
    run_migrations_online()
