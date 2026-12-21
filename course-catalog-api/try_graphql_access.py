import httpx
BASE="http://localhost:8000/graphql"
def token(email,password):
    return httpx.post("http://localhost:8000/auth/login",data={"username":email,"password":password}).json()["access_token"]
admin=token("admin@example.com","admin-demo-password")
aigerim=token("aigerim@example.com","aigerim-demo-pass")
def probe(query, bearer=None):
    headers={"Authorization":f"Bearer {bearer}"} if bearer else {}
    return httpx.post(BASE,json={"query":query},headers=headers).json()
cases=[("public courses", "{ courses { id } }", None, False),
       ("me requires login", "{ me { email } }", None, True),
       ("me student", "{ me { email role } }", aigerim, False),
       ("students admin", "{ students { id } }", admin, False),
       ("students student", "{ students { id } }", aigerim, True),
       ("student own email", "{ student(id: \"1\") { email } }", aigerim, False),
       ("student name lookup", "{ student(id: \"2\") { name } }", aigerim, False),
       ("student private email", "{ student(id: \"2\") { email } }", aigerim, True),
       ("all enrollments private", "{ enrollments { id } }", aigerim, True)]
passed=0
for name,query,bearer,denied in cases:
    result=probe(query,bearer); errors=result.get("errors",[])
    ok=bool(errors)==denied
    if name == "student private email":
        ok = (len(errors) == 1 and result.get("data", {}).get("student", {}).get("email") is None
              and errors[0].get("path") == ["student", "email"])
    passed += ok
    print(("ok  " if ok else "FAIL"),name,"errors="+str(len(errors)),result.get("data"))
print(f"{passed} of {len(cases)} as expected")
