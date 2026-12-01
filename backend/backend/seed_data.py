"""
Step 19 — Seed sample data into the database.

Run this ONCE after the tables exist (they auto-create on first app run)
to populate reference data (panel catalog) and a few demo accounts so you
have something to log in with / show your teacher immediately.

Usage:
    python seed_data.py
"""

from app import create_app
from app.extensions import db
from app.models.models import User, VendorProfile, PanelCatalog


def seed():
    app = create_app()
    with app.app_context():
        # --- Panel catalog (matches the specs used in Phase 1's data generator) ---
        if PanelCatalog.query.count() == 0:
            catalog = [
                PanelCatalog(
                    panel_type="Monocrystalline",
                    efficiency_area_needed_m2_per_kw=5.5,
                    cost_per_kw=900,
                    description="Highest efficiency, best for limited roof space.",
                ),
                PanelCatalog(
                    panel_type="Polycrystalline",
                    efficiency_area_needed_m2_per_kw=6.5,
                    cost_per_kw=700,
                    description="Balanced efficiency and cost, good default choice.",
                ),
                PanelCatalog(
                    panel_type="Thin-Film",
                    efficiency_area_needed_m2_per_kw=9.0,
                    cost_per_kw=500,
                    description="Cheapest and most flexible, needs more roof area.",
                ),
            ]
            db.session.add_all(catalog)
            print(f"Seeded {len(catalog)} panel catalog entries.")
        else:
            print("Panel catalog already seeded, skipping.")

        # --- Demo accounts (safe to re-run: skips if emails already exist) ---
        demo_users = [
            {"name": "Demo Customer", "email": "demo.customer@example.com", "role": "customer"},
            {"name": "Demo Vendor", "email": "demo.vendor@example.com", "role": "vendor"},
            {"name": "Demo Admin", "email": "demo.admin@example.com", "role": "admin"},
        ]
        created = 0
        for u in demo_users:
            if not User.query.filter_by(email=u["email"]).first():
                user = User(name=u["name"], email=u["email"], role=u["role"])
                user.set_password("demo1234")  # demo only -- change in real use
                db.session.add(user)
                db.session.flush()  # get user.id before commit

                if u["role"] == "vendor":
                    db.session.add(VendorProfile(
                        user_id=user.id,
                        company_name="Sunrise Solar Installers",
                        service_area="Indore, MP",
                        phone="+91-90000-00000",
                        rating=4.5,
                    ))
                created += 1

        db.session.commit()
        print(f"Seeded {created} new demo users (skipped {len(demo_users) - created} already existing).")
        print("\nDemo login credentials (password for all: demo1234):")
        for u in demo_users:
            print(f"  {u['role']:10s} -> {u['email']}")


if __name__ == "__main__":
    seed()
