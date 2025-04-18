import time
from multiprocessing import Queue

# 프로세스 간 통신을 위한 큐 (초기화는 main.py에서 수행)
teachable_queue = None
response_queue = None


def set_queues(t_queue, r_queue):
    """메인 프로세스에서 전달된 큐를 저장"""
    global teachable_queue, response_queue
    teachable_queue = t_queue
    response_queue = r_queue


def get_color():
    """Teachable Machine 프로세스에서 현재 물체 색상을 받아옴"""
    if teachable_queue is None or response_queue is None:
        print("[Error]: Teachable Machine과 연결되지 않았습니다. `set_queues()`를 먼저 호출하세요.")
        return "Unknown"

    try:
        teachable_queue.put("predict")  # Teachable Machine에 예측 요청
        color_result = response_queue.get(timeout=3)  # 최대 3초 대기 후 응답이 없으면 예외 발생
        return color_result.get("label", "Unknown")  # 예측된 색상 반환
    except Exception:
        print("[Warning]: Teachable Machine 응답 없음, 기본값 'Unknown' 반환")
        return "Unknown"


def printp(text):
    """시스템 메시지를 출력"""
    print("[System]:", text)


def move(direction):
    """왼쪽 또는 오른쪽으로 이동 (테스트용)"""
    if teachable_queue is None or response_queue is None:
        print("[Error]: Teachable Machine과 연결되지 않았습니다. `set_queues()`를 먼저 호출하세요.")
        return

    time.sleep(1)
    if direction == "left":
        printp("moved left")
    elif direction == "right":
        printp("moved right")
    else:
        printp(f"Invalid direction: {direction}")
