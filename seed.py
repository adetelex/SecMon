"""Run once after first install:  python seed.py

Creates the default RBAC roles/permissions and an initial admin account.
Safe to re-run; it only inserts records that don't already exist.
"""
import sys

from app import create_app
from app.extensions import db
from app.models import Role, Permission, User

PERMISSIONS = [
    ("asset.view", "View assets"),
    ("asset.create", "Create assets"),
    ("asset.edit", "Edit assets"),
    ("asset.delete", "Delete assets"),
    ("scan.view", "View scans and scan jobs"),
    ("scan.manage", "Create/edit/delete scan jobs"),
    ("scan.execute", "Launch scans"),
    ("finding.triage", "Change finding status (acknowledge/resolve)"),
    ("report.generate", "Generate reports"),
    ("report.view", "Download reports"),
    ("audit.view", "View the audit log"),
    ("user.manage", "Manage users and roles"),
]

ROLES = {
    "Administrator": [code for code, _ in PERMISSIONS],  # everything
    "Security Analyst": [
        "asset.view", "asset.create", "asset.edit",
        "scan.view", "scan.manage", "scan.execute",
        "finding.triage", "report.generate", "report.view",
    ],
    "Viewer": ["asset.view", "scan.view", "report.view"],
}


def run():
    app = create_app(start_scheduler=False)
    with app.app_context():
        db.create_all()

        perm_objs = {}
        for code, desc in PERMISSIONS:
            p = Permission.query.filter_by(code=code).first()
            if not p:
                p = Permission(code=code, description=desc)
                db.session.add(p)
            perm_objs[code] = p
        db.session.flush()

        role_objs = {}
        for role_name, perm_codes in ROLES.items():
            r = Role.query.filter_by(name=role_name).first()
            if not r:
                r = Role(name=role_name, description=f"{role_name} role")
                db.session.add(r)
                db.session.flush()
            r.permissions = [perm_objs[c] for c in perm_codes]
            role_objs[role_name] = r
        db.session.commit()

        if not User.query.filter_by(username="admin").first():
            admin_password = "ChangeMe123!"
            admin = User(username="admin", email="admin@example.local")
            admin.set_password(admin_password)
            admin.roles = [role_objs["Administrator"]]
            db.session.add(admin)
            db.session.commit()
            print(f"Created admin user -> username: admin  password: {admin_password}")
            print("IMPORTANT: change this password immediately after first login.")
        else:
            print("Admin user already exists, skipping.")

        print("Seed complete. Roles:", ", ".join(role_objs.keys()))


if __name__ == "__main__":
    run()
