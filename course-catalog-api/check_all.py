"""Black-box smoke and negative checks for the local Compose stack."""
import os, sys, time, uuid
import httpx
BASE = os.getenv("API_URL", "http://localhost:8000")
checks = []
def check(name, condition):
    checks.append((name, bool(condition)))
    print(f"{'PASS' if condition else 'FAIL'} {name}")

try:
  with httpx.Client(base_url=BASE, timeout=10) as c:
    for _ in range(30):
      try:
        if c.get("/health").status_code == 200: break
      except httpx.HTTPError: time.sleep(1)
    health = c.get("/health")
    check("health endpoint", health.status_code == 200 and health.json().get("status") == "ok")
    courses = c.get("/courses")
    check("public course catalog", courses.status_code == 200 and len(courses.json()) >= 1)
    check("unknown course returns 404", c.get("/courses/not-a-course").status_code == 404)
    check("invalid course filter returns 422", c.get("/courses", params={"level":"injection"}).status_code == 422)
    check("private profile rejects guest", c.get("/me").status_code == 401)
    check("public enrollment counters", c.get("/stats/courses").status_code == 200)
    student_login = c.post("/auth/login", data={"username":"aigerim@example.com","password":"aigerim-demo-pass"})
    admin_login = c.post("/auth/login", data={"username":"admin@example.com","password":"admin-demo-password"})
    check("demo student login", student_login.status_code == 200)
    check("demo admin login", admin_login.status_code == 200)
    if student_login.status_code == 200 and admin_login.status_code == 200:
      student_token = student_login.json()["access_token"]; admin_token = admin_login.json()["access_token"]
      student = {"Authorization": f"Bearer {student_token}"}; admin = {"Authorization": f"Bearer {admin_token}"}
      me = c.get("/me", headers=student)
      check("JWT protected profile", me.status_code == 200 and me.json()["role"] == "student")
      check("student cannot list admin enrollments", c.get("/enrollments",headers=student).status_code == 403)
      check("authenticated WebSocket ticket", c.post("/ws/ticket",headers=student).status_code == 200)
      check("unauthenticated like rejected", c.post("/courses/modern-frontend/like").status_code == 401)
      check("invalid login rejected", c.post("/auth/login",data={"username":f"invalid-{uuid.uuid4().hex}@example.test","password":"wrong-password"}).status_code == 401)
      suffix = uuid.uuid4().hex[:12]
      course_id = f"check-{suffix}"; enrollment_id = None
      course_data = {"id":course_id,"title":"Smoke Course","description":"Temporary check course","credits":1,"level":"beginner"}
      try:
        check("admin creates course", c.post("/courses",json=course_data,headers=admin).status_code == 201)
        check("student cannot create course", c.post("/courses",json={**course_data,"id":course_id+"-blocked"},headers=student).status_code == 403)
        lesson = c.post(f"/courses/{course_id}/lessons",json={"position":1,"title":"Sample lesson","durationSeconds":30,"isPreview":False},headers=admin)
        check("admin creates lesson", lesson.status_code == 201)
        if lesson.status_code == 201:
          lesson_id = lesson.json()["id"]
          draft = c.get(f"/lessons/{lesson_id}",headers=admin)
          check("admin can see video-less draft", draft.status_code == 200)
          invalid_video = c.put(f"/lessons/{lesson_id}/video",content=b"<html>not video</html>",headers={**admin,"Content-Type":"video/mp4"})
          check("video signature validation", invalid_video.status_code == 415)
          video = b"\x00\x00\x00\x18ftypmp42" + b"\x00"*128
          uploaded = c.put(f"/lessons/{lesson_id}/video",content=video,headers={**admin,"Content-Type":"application/octet-stream","Content-Disposition":"attachment; filename=../../x.mp4"})
          check("admin uploads signature-checked MP4", uploaded.status_code == 200 and "video_path" not in uploaded.text)
          check("student without enrollment cannot view lesson", c.get(f"/lessons/{lesson_id}",headers=student).status_code == 403)
          enrollment = c.post("/enrollments",json={"courseId":course_id,"studentId":me.json()["student_id"]},headers=student)
          check("student enrolls in course", enrollment.status_code == 201)
          if enrollment.status_code == 201:
            enrollment_id = enrollment.json()["id"]
            check("duplicate enrollment conflicts", c.post("/enrollments",json={"courseId":course_id,"studentId":me.json()["student_id"]},headers=student).status_code == 409)
            check("enrolled student reads lesson", c.get(f"/lessons/{lesson_id}",headers=student).status_code == 200)
            range_response = c.get(f"/lessons/{lesson_id}/video",headers={**student,"Range":"bytes=0-9"})
            check("video supports partial Range", range_response.status_code == 206 and len(range_response.content) == 10)
            check("invalid video Range rejected", c.get(f"/lessons/{lesson_id}/video",headers={**student,"Range":"bytes=999-"}).status_code == 416)
            progress = c.put(f"/lessons/{lesson_id}/progress",json={"completed":True},headers=student)
            check("lesson progress updates", progress.status_code == 200 and progress.json().get("completed") is True)
            summary = c.get(f"/courses/{course_id}/progress",headers=student)
            check("course progress summary", summary.status_code == 200 and summary.json().get("percent") == 100)
            cancelled = c.delete(f"/enrollments/{enrollment_id}",headers=student)
            check("student cancels own enrollment", cancelled.status_code == 204)
            enrollment_id = None
          check("guest cannot mark progress", c.put(f"/lessons/{lesson_id}/progress",json={"completed":True}).status_code == 401)
        check("mock semantic search", c.get("/search",params={"q":"FastAPI backend"},headers=student).status_code == 200)
        ask = c.post("/ai/ask",json={"question":"How do I learn FastAPI backend?"},headers=student)
        check("mock catalog answer has sources", ask.status_code == 200 and bool(ask.json().get("sources")))
      finally:
        if enrollment_id: c.delete(f"/enrollments/{enrollment_id}",headers=admin)
        c.delete(f"/courses/{course_id}",headers=admin)
except httpx.HTTPError as exc:
  print(f"FAIL API unavailable: {exc}"); sys.exit(1)
passed = sum(ok for _, ok in checks)
print(f"{passed} of {len(checks)} as expected")
sys.exit(0 if passed == len(checks) else 1)
