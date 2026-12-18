"""Demo accounts (shared foundation)."""

import uuid

from app.core.config import settings
from app.models.user import ROLE_CLASSES

ORDER = 0

PEOPLE = [
    ("owner", "owner@nestdemo.com", "Rafiq Ahmed", "01711000100", {"organization_name": "Nest Living Ltd."}),
    ("manager", "manager@nestdemo.com", "Nusrat Jahan", "01711000101", {"employee_code": "MGR-01"}),
    ("manager", "manager2@nestdemo.com", "Imran Hossain", "01711000102", {"employee_code": "MGR-02"}),
    ("tenant", "tanvir@nestdemo.com", "Tanvir Rahman", "01811000201", {"institution": "BRAC University", "guardian_name": "Abdur Rahman"}),
    ("tenant", "sadia@nestdemo.com", "Sadia Islam", "01811000202", {"institution": "North South University"}),
    ("tenant", "arif@nestdemo.com", "Arif Hasan", "01811000203", {"occupation": "Software engineer"}),
    ("tenant", "mitu@nestdemo.com", "Mitu Akter", "01811000204", {"institution": "Dhaka University"}),
    ("tenant", "rakib@nestdemo.com", "Rakib Chowdhury", "01811000205", {"occupation": "Banker"}),
    ("tenant", "nabila@nestdemo.com", "Nabila Karim", "01811000206", {"institution": "BRAC University"}),
    ("tenant", "farhan@nestdemo.com", "Farhan Kabir", "01811000207", {"institution": "IUB"}),
    ("maintenance_staff", "plumber@nestdemo.com", "Selim Mia", "01911000301", {"specialty": "plumbing"}),
    ("maintenance_staff", "electrician@nestdemo.com", "Jamal Uddin", "01911000302", {"specialty": "electrical"}),
    ("gatekeeper", "gate@nestdemo.com", "Kamal Hossain", "01911000303", {"shift": "day"}),
]


def run(db, ctx) -> None:
    users = {}
    for role, email, name, phone, extra in PEOPLE:
        user_id = uuid.uuid4()
        if settings.auth_mode == "supabase":
            from app.services.user_service import UserService

            user_id = UserService._create_supabase_auth_user(email, settings.seed_password, name)
        user = ROLE_CLASSES[role](id=user_id, email=email, full_name=name, phone=phone, **extra)
        db.add(user)
        users[email.split("@")[0]] = user
    db.flush()
    ctx["users"] = users
