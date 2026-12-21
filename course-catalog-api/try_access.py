"""Exercise representative REST permissions for admin and student roles."""
import httpx
BASE = "http://localhost:8000"
ACCOUNTS = [("admin@example.com", "admin-demo-password"), ("aigerim@example.com", "aigerim-demo-pass")]
checks = [
    ("GET", "/courses", 200, 200), ("GET", "/me", 200, 200),
    ("GET", "/enrollments", 200, 403), ("GET", "/students/1", 200, 200),
    ("GET", "/students/2", 200, 403), ("POST", "/enrollments", (201, 409), (201, 409)),
    ("GET", "/students/1/enrollments", 200, 200),
]
tokens=[]
for email,password in ACCOUNTS:
    r=httpx.post(f"{BASE}/auth/login",data={"username":email,"password":password}); r.raise_for_status()
    tokens.append(r.json()["access_token"])
passed=0
for method,path,admin_expected,student_expected in checks:
    got=[]
    for index,token in enumerate(tokens):
        response=httpx.request(method, f"{BASE}{path}",headers={"Authorization":f"Bearer {token}"},
            json={"courseId":"web-security","studentId":1} if method=="POST" else None)
        got.append(response.status_code)
    expected=[admin_expected,student_expected]
    matches=[actual==wanted if isinstance(wanted,int) else actual in wanted for actual,wanted in zip(got,expected)]
    ok=all(matches); passed+=sum(matches)
    print(("ok  " if ok else "FAIL"),method,path,got,"expected",expected)
print(f"{passed} of {2*len(checks)} role checks matched")
