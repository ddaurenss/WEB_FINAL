"""Send a student request and print its HTTP status, media type, and body."""

import sys

import httpx

name, email = sys.argv[1], sys.argv[2]
login = httpx.post("http://localhost:8000/auth/login", data={
    "username": "admin@example.com", "password": "admin-demo-password"
})
login.raise_for_status()
response = httpx.post(
    "http://localhost:8000/students", json={"name": name, "email": email},
    headers={"Authorization": f"Bearer {login.json()['access_token']}"},
)
print(response.status_code, response.headers["content-type"])
print(response.text)
