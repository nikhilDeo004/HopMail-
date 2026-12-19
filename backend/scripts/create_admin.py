import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.user import User

parser = argparse.ArgumentParser()
parser.add_argument("--email", required=True)
parser.add_argument("--name", required=True)
parser.add_argument("--password", required=True)
args = parser.parse_args()

db = SessionLocal()

if db.query(User).filter(User.email == args.email.lower()).first():
    print("This email already exists")
    sys.exit(1)

db.add(
    User(
        name=args.name,
        email=args.email.lower(),
        password_hash=hash_password(args.password),
        role="Admin",
        is_verified=True,
        is_active=True,
    )
)
db.commit()
print("Admin created:", args.email)