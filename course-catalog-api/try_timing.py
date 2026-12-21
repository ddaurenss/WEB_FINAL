import statistics, time, httpx
BASE="http://localhost:8000/auth/login"
def measure(email,password,n=8):
    values=[]
    for _ in range(n):
        start=time.perf_counter(); httpx.post(BASE,data={"username":email,"password":password}); values.append((time.perf_counter()-start)*1000)
    return round(statistics.median(values),2)
print("median ms, known account:",measure("aigerim@example.com","aigerim-demo-pass"))
print("median ms, unknown account:",measure("nobody@example.com","wrong-password"))
