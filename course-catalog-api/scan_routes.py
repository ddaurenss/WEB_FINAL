"""Print anonymous/student/admin status codes for the REST route inventory."""
import httpx

BASE="http://localhost:8000"
def login(email,password):
    response=httpx.post(BASE+"/auth/login",data={"username":email,"password":password})
    response.raise_for_status()
    return {"Authorization":f"Bearer {response.json()['access_token']}"}
STUDENT=login("aigerim@example.com","aigerim-demo-pass")
ADMIN=login("admin@example.com","admin-demo-password")
ROUTES=[
    ("GET","/",None), ("GET","/courses",None), ("GET","/courses/web-security",None),
    ("POST","/courses/__scanner_missing__/like",None),
    ("POST","/students",{"name":"Scanner","email":"aigerim@example.com"}),
    ("GET","/students/2",None), ("GET","/students/2/enrollments",None),
    ("GET","/stats/courses",None), ("GET","/me",None), ("GET","/enrollments",None),
    ("POST","/enrollments",{"courseId":"__scanner_missing__","studentId":2}),
]
print(f"{'method':<6} {'path':<39} {'anon':>5} {'student':>8} {'admin':>6}")
for method,path,body in ROUTES:
    codes=[]
    for headers in ({},STUDENT,ADMIN):
        response=httpx.request(method,BASE+path,headers=headers,json=body)
        codes.append(response.status_code)
    print(f"{method:<6} {path:<39} {codes[0]:>5} {codes[1]:>8} {codes[2]:>6}")
