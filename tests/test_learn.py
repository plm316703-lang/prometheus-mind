from prometheus_mind.learn import new_record    #테스트 함수 불러오기 

#임시로 값을 넣어 제대로 저장되었는지 테스트 
def test_new_record_keeps_topic_and_source_note():
    result = new_record("for반복문","점프 투 파이썬")   #시험용 값으로 기록 한건을 만든다 
    assert result["topic"] == "for반복문"           #topic 칸을 꺼내서 넣은 값과 같은지
    assert result["source_note"] == "점프 투 파이썬"  #source_note 칸을 꺼내서 넣은 값과 같은지 