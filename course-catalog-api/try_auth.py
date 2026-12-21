"""Six login and /me checks for the demo accounts."""
import httpx

BASE="http://localhost:8000"
CASES=[
    ("admin login", "admin@example.com", "admin-demo-password", 200),
    ("admin /me", "admin@example.com", "admin-demo-password", 200),
    ("student login", "aigerim@example.com", "aigerim-demo-pass", 200),
    ("student /me", "aigerim@example.com", "aigerim-demo-pass", 200),
    ("wrong password", "aigerim@example.com", "wrong", 401),
    ("unknown e-mail", "nobody@example.com", "wrong", 401),
]
passed=0
for index,(name,email,password,expected) in enumerate(CASES):
    login=httpx.post(BASE+"/auth/login",data={"username":email,"password":password})
    if expected==401:
        ok=login.status_code==401 and login.json().get("detail")=="Invalid e-mail or password"
    elif index in (1,3):
        token=login.json()["access_token"] if login.is_success else ""
        me=httpx.get(BASE+"/me",headers={"Authorization":f"Bearer {token}"})
        ok=login.status_code==200 and me.status_code==200 and me.json()["email"]==email
    else:
        ok=login.status_code==expected and bool(login.json().get("access_token"))
    passed+=ok
    print(("ok  " if ok else "FAIL"),name,login.status_code)
print(f"{passed} of {len(CASES)} as expected")
