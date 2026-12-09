# cli.py 화면 담당 - 안내를 보여주고 입력을 받아 learn·store함수를 부른다.
from datetime import date
from prometheus_mind.store import load_records
from prometheus_mind.learn import due_reviews



#프로그램이 하는일 
def main():
    print("PROMETHEUS v0.1")
    records = load_records()            #기록불러오기
    today = date.today()                #오늘 날짜
    due = due_reviews(records, today)   #오늘 복습 목록 due에 담음

    if not due:
        print("오늘 복습할 것이 없습니다.") 
    else:
        for study in due:
            print(f"주제: {study['record']['topic']} / 복습 차수: {study['days']}")
    
#이 파일을 직접 실행했을때만 main()을 부른다. 
if __name__ == "__main__":
    main()

