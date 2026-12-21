"""Probe representative GraphQL fields anonymously and as a student."""
import httpx

url="http://localhost:8000/graphql"
login=httpx.post("http://localhost:8000/auth/login",data={"username":"aigerim@example.com","password":"aigerim-demo-pass"})
login.raise_for_status()
student={"Authorization":f"Bearer {login.json()['access_token']}"}
fields=[("anonymous","{ courses { id } }",{}),
        ("anonymous","{ course(id: \"web-security\") { id } }",{}),
        ("anonymous","{ me { id } }",{}), ("anonymous","{ students { id } }",{}),
        ("anonymous","{ student(id: \"1\") { id } }",{}), ("anonymous","{ enrollments { id } }",{}),
        ("anonymous","{ courses { enrollments { id } } }",{}),
        ("student","{ student(id: \"1\") { enrollments { id } } }",student),
        ("student","{ student(id: \"2\") { email } }",student)]
for role,query,headers in fields:
    result=httpx.post(url,json={"query":query},headers=headers).json()
    errors=result.get("errors",[])
    print(("closed" if errors else "OPEN"),role,query,"=>",errors[0]["message"] if errors else "returned data")
