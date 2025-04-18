import json
import os
import time
from multiprocessing import Process, Queue
from llm import LLM
from teachable_machine import TeachableMachineProcess
import command  # command.py 임포트

# 실행할 코드 템플릿
code_format = """
from command import *

{user_code}

if __name__ == "__main__":
    user_code()
"""

if __name__ == "__main__":
    # Teachable Machine과 통신을 위한 큐 생성
    teachable_queue = Queue()
    response_queue = Queue()
    ready_queue = Queue()  # 🔹 Teachable Machine 준비 신호 받기 위한 Queue

    # command.py에 큐 전달
    command.set_queues(teachable_queue, response_queue)

    # Teachable Machine 프로세스 시작 (준비 신호를 받을 Queue 추가)
    teachable_machine = TeachableMachineProcess(
        teachable_queue, response_queue, ready_queue
    )
    teachable_machine.start()

    # 🔹 Teachable Machine 준비 완료까지 대기
    print("⏳ Teachable Machine이 준비될 때까지 대기 중...")
    while True:
        if not ready_queue.empty():
            signal = ready_queue.get()
            if signal == "READY":
                break
        time.sleep(0.1)  # CPU 부하 방지

    print("🚀 Teachable Machine 준비 완료! 메인 루프 시작.")

    llm_model = LLM()
    current_process = None

    while True:
        if current_process is None or not current_process.is_alive():
            user_message = input("[User]:")
            response = llm_model.gpt_response(user_message)
            json_response = json.loads(response)
            code = code_format.format(user_code=json_response["code"])

            # 생성된 코드를 임시 파일에 저장
            file_name = "output.py"
            with open(file_name, "w", encoding="utf-8") as f:
                f.write(code)

            # 이전 프로세스 종료
            if current_process and current_process.is_alive():
                current_process.terminate()
                current_process.join()

            # 새로운 프로세스 실행 (파일 형태로 실행)
            current_process = Process(
                target=os.system, args=(f"python {os.path.abspath(file_name)}",)
            )
            current_process.start()
