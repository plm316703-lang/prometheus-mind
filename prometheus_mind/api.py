from fastapi import FastAPI
from dotenv import load_dotenv  # .env 파일을 읽어 환경 변수(os.environ)에 넣어 주는 도구


app = FastAPI()  #FastAPI를 app변수에 담는다.

@app.get("/api/health") #api요청이 들어오면, health 함수 작동
def health():
    return {"status": "ok"} #키와 값을 돌려준다.

# .env 파일을 읽어 환경 변수에 넣는다. 이미 있는 환경 변수는 덮어쓰지 않는다
def load_env(path):
    load_dotenv(path)    # 받은 경로의 .env를 읽는다