"""One genuine access token and eight deliberately forged variants."""
import base64
import json
from datetime import datetime, timedelta, timezone
import httpx
import jwt
from config import settings
from security import ALGORITHM

BASE="http://localhost:8000"
login=httpx.post(BASE+"/auth/login",data={"username":"aigerim@example.com","password":"aigerim-demo-pass"})
login.raise_for_status()
valid=login.json()["access_token"]
claims=jwt.decode(valid,settings.secret_key,algorithms=[ALGORITHM],options={"verify_exp":False})
now=datetime.now(timezone.utc)
def sign(payload,key=None): return jwt.encode(payload,key or settings.secret_key,algorithm=ALGORITHM)
def b64(data): return base64.urlsafe_b64encode(data).rstrip(b"=").decode()
header,payload,signature=valid.split(".")
altered={**claims,"sub":"1","role":"admin"}
edited=header+"."+b64(json.dumps(altered,separators=(",",":")).encode())+"."+signature
none_token=b64(json.dumps({"alg":"none","typ":"JWT"}).encode())+"."+b64(json.dumps(altered,separators=(",",":")).encode())+"."
cases=[
 ("valid token",valid,200),
 ("expired",sign({**claims,"exp":now-timedelta(minutes=1)}),401),
 ("signed with another key",sign(claims,"some-other-secret-key-which-is-long-enough"),401),
 ("another issuer",sign({**claims,"iss":"attacker"}),401),
 ("no exp",sign({k:v for k,v in claims.items() if k!="exp"}),401),
 ("sub is not a number",sign({**claims,"sub":"abc"}),401),
 ("sub of a missing user",sign({**claims,"sub":"999999"}),401),
 ("payload edited, old signature",edited,401),
 ("alg none, no signature",none_token,401),
]
failed=0
for title,token,expected in cases:
 response=httpx.get(BASE+"/me",headers={"Authorization":f"Bearer {token}"})
 payload=response.json()
 ok=response.status_code==expected and (expected!=401 or payload.get("detail")=="Invalid or expired token")
 failed+=not ok
 print(f"{'ok  ' if ok else 'FAIL'} {title:<31} {response.status_code}  {payload.get('email',payload.get('detail','-'))}")
print(f"{len(cases)-failed} of {len(cases)} as expected")
