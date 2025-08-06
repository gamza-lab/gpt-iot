import asyncio
import json
import time

from webcam.webcam import DroidCamWebReader
from llm.image_analyzer import LLMImageAnalyzer
from microbit.controller import MicrobitController

PROMPT = "이미지에 장애물이나 빨간 물체가 있으면 멈춰"
STREAM_URL = "http://192.168.35.159:4747/video"

async def analyze_and_control(analyzer, controller, frame, prompt):
    start_time = time.time()
    try:
        response = await analyzer.analyze(frame, prompt)
        elapsed = time.time() - start_time
        print("🧠 GPT 응답:", response)
        print(f"⏱️ 응답 시간: {elapsed:.2f}초")

        # 응답에서 JSON 파싱 시도
        try:
            result = json.loads(response)
            action = result.get("action")
            if action:
                await controller.send_commands(action)
        except json.JSONDecodeError:
            print("⚠️ GPT 응답을 JSON으로 해석할 수 없습니다.")

    except Exception as e:
        print(f"❌ 분석 실패: {e}")

async def main():
    analyzer = LLMImageAnalyzer()
    controller = MicrobitController()
    webcam = DroidCamWebReader(STREAM_URL)

    await controller.connect()
    webcam.connect()

    try:
        while True:
            frame = webcam.read()
            if frame is not None:
                asyncio.create_task(analyze_and_control(analyzer, controller, frame, PROMPT))
            await asyncio.sleep(1)
    except KeyboardInterrupt:
        print("🛑 종료됨")
    finally:
        webcam.release()
        await controller.disconnect()

if __name__ == "__main__":
    asyncio.run(main())