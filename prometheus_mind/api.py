from fastapi import FastAPI


app = FastAPI()  #FastAPI를 app변수에 담는다.

@app.get("/api/health") #api요청이 들어오면, health 함수 작동
def health():
    return {"status": "ok"} #키와 값을 돌려준다.