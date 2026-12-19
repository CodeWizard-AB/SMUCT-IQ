from sqlmodel import Session, select
from backend.app.database.session import engine
from backend.app.models import Role

# Define the initial roles required by SMUCT IQ.
INITIAL_ROLES = [
    {
        "name": "student",
        "description": "Student access to examinations and permitted results.",
    },
    {
        "name": "teacher",
        "description": "Teacher access to examination and question management.",
    },
    {
        "name": "admin",
        "description": "Administrative access to university-wide management.",
    },
]


# Define a function to initialize the system roles.
def seed_roles() -> None:

    # Open a database session using the existing engine.
    with Session(engine) as session:

        # Process each predefined role.
        for role_data in INITIAL_ROLES:

            # Check whether the role already exists.
            existing_role = session.exec(
                select(Role).where(Role.name == role_data["name"])
            ).first()

            # Skip roles that are already present.
            if existing_role:
                print(f"Role already exists: {role_data['name']}")
                continue

            # Create a new role database object.
            role = Role(
                name=role_data["name"],
                description=role_data["description"],
            )

            # Add the new role to the current transaction.
            session.add(role)

            # Report the role that is being created.
            print(f"Creating role: {role_data['name']}")

        # Persist all newly created roles.
        session.commit()

        # Confirm successful initialization.
        print("System role initialization completed.")


# Execute the initialization function when this file runs directly.
if __name__ == "__main__":

    # Initialize the predefined system roles.
    seed_roles()
