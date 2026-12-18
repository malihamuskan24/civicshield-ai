from sqlalchemy import select

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import AdminUser, Department

DEFAULT_DEPARTMENTS = [
    {
        "name": "Roads & Infrastructure",
        "slug": "roads-infrastructure",
        "description": "Potholes, damaged sidewalks, road cave-ins, and traffic signage.",
    },
    {
        "name": "Sanitation & Waste",
        "slug": "sanitation-waste",
        "description": "Illegal dumping, overflowing bins, and uncollected garbage.",
    },
    {
        "name": "Water & Drainage",
        "slug": "water-drainage",
        "description": "Water pipe leaks, blocked storm drains, and sewage overflow.",
    },
    {
        "name": "Street Lighting & Electrical",
        "slug": "street-lighting",
        "description": "Broken streetlights, exposed wiring, and dark public intersections.",
    },
    {
        "name": "Parks & Public Safety",
        "slug": "parks-public-safety",
        "description": "Fallen trees, damaged park fixtures, and general public hazards.",
    },
]


def seed_database() -> None:
    """Create tables if needed and seed default departments and a demo admin user."""
    print("Run Alembic migrations before seeding: python -m alembic -c alembic.ini upgrade head")

    with SessionLocal() as db:
        for dept_data in DEFAULT_DEPARTMENTS:
            exists = db.scalar(select(Department).where(Department.slug == dept_data["slug"]))
            if not exists:
                db.add(Department(**dept_data))

        admin_email = "admin@civicshield.local"
        existing_admin = db.scalar(select(AdminUser).where(AdminUser.email == admin_email))
        if not existing_admin:
            db.add(
                AdminUser(
                    email=admin_email,
                    full_name="CivicShield Lead Admin",
                    password_hash=hash_password("admin123"),
                    role="admin",
                )
            )

        db.commit()
    print("Seed completed: departments and default admin (admin@civicshield.local / admin123) ready.")


if __name__ == "__main__":
    seed_database()
