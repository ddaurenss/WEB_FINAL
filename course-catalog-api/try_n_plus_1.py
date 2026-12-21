"""Count SQL queries for nested GraphQL queries."""

import httpx

URL = "http://localhost:8000/graphql"
login = httpx.post("http://localhost:8000/auth/login", data={
    "username": "admin@example.com", "password": "admin-demo-password"
})
login.raise_for_status()
HEADERS = {"Authorization": f"Bearer {login.json()['access_token']}"}
QUERIES = [
    (
        "students → enrollments → course",
        "{ students { name enrollments { course { title } } } }",
    ),
    (
        "enrollments → course, student",
        "{ enrollments { id course { title } student { name } } }",
    ),
]

for title, query in QUERIES:
    response = httpx.post(URL, json={"query": query}, headers=HEADERS)
    response.raise_for_status()
    payload = response.json()
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    rows = len(next(iter(payload["data"].values())))
    queries = response.headers["x-sql-queries"]
    print(f"{title:<34} rows: {rows:<3} SQL queries: {queries}")
