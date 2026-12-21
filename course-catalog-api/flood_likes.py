"""Send twelve aliased like mutations in one GraphQL request."""

import httpx

URL = "http://localhost:8000/graphql"
login = httpx.post("http://localhost:8000/auth/login", data={
    "username": "admin@example.com", "password": "admin-demo-password"
})
login.raise_for_status()
HEADERS = {"Authorization": f"Bearer {login.json()['access_token']}"}
operations = " ".join(
    f'a{i}: likeCourse(id: "api-design") {{ course {{ likes }} }}'
    for i in range(1, 13)
)
response = httpx.post(URL, json={"query": "mutation { " + operations + " }"}, headers=HEADERS)
body = response.json()
print("HTTP status:", response.status_code)
if body.get("errors"):
    print("error:", body["errors"][0]["message"])
else:
    print("likes:", [body["data"][f"a{i}"]["course"]["likes"] for i in range(1, 13)])
print("SQL queries:", response.headers["x-sql-queries"])
