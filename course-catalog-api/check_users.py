from sqlalchemy import select
from db import SessionLocal
from models import User
from seed_users import USERS
from security import password_hash

with SessionLocal() as db:
    found = {user.email: user for user in db.scalars(select(User))}
roles_ok = all(email in found and (found[email].role, found[email].student_id) == (role, sid)
               for email, role, sid, _ in USERS)
hashes_ok = all(email in found and found[email].password_hash.startswith("$argon2id$")
                for email, *_ in USERS)
passwords_ok = all(email in found and password_hash.verify(password, found[email].password_hash)
                   for email, _, _, password in USERS)
print(f"users={len(found)}/4 roles_and_links={'ok' if roles_ok else 'FAIL'} "
      f"argon2id={'ok' if hashes_ok else 'FAIL'} passwords={'ok' if passwords_ok else 'FAIL'}")
raise SystemExit(0 if len(found) == 4 and roles_ok and hashes_ok and passwords_ok else 1)
