import time

def generate_code_from_user(prompt: str) -> str:
    return (
        "def decide_action(data):\n"
        "    if data.get('obstacle'):\n"
        "        return 'backward'\n"
        "    elif data.get('red_object_detected'):\n"
        "        return 'stop'\n"
        "    return 'forward'\n"
    )

def main():
    # 1. 사용자 입력 (한 번만)
    prompt = input("명령어를 입력하세요 > ")
    code = generate_code_from_user(prompt)
    print("\n✅ 생성된 코드:\n" + code)

    # 2. 코드 실행 → decide_action 함수 등록
    local_vars = {}
    try:
        exec(code, {}, local_vars)
        decide_action = local_vars.get("decide_action")
        if not decide_action:
            print("❌ decide_action 함수가 생성되지 않았습니다.")
            return
    except Exception as e:
        print("🚨 코드 실행 오류:", e)
        return

    # 3. 메인 루프 (계속 이미지 분석)
    while True:
        # 예시용 가짜 이미지 분석 결과
        fake_image_result = {
            "obstacle": False,
            "red_object_detected": True
        }

        try:
            command = decide_action(fake_image_result)
            print(f"🚗 실행 명령: {command}")
        except Exception as e:
            print("🚨 decide_action 실행 오류:", e)

        time.sleep(2)

if __name__ == "__main__":
    main()
