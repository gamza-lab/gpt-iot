import cv2
import numpy as np
import aiohttp
import asyncio

# ESP32-CAM의 /stream URL
stream_url = "http://192.168.35.206/stream"


async def fetch_frame(session):
    """비동기식으로 /stream 엔드포인트에서 한 프레임 가져오기."""
    byte_data = b""
    try:
        async with session.get(stream_url) as response:
            async for chunk in response.content.iter_chunked(1024):
                byte_data += chunk
                # JPEG 프레임의 끝을 찾음
                a = byte_data.find(b"\xff\xd8")  # JPEG 시작
                b = byte_data.find(b"\xff\xd9")  # JPEG 끝
                if a != -1 and b != -1:
                    jpg = byte_data[a : b + 2]
                    byte_data = byte_data[b + 2 :]
                    frame = cv2.imdecode(
                        np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR
                    )
                    return frame
    except aiohttp.ClientError as e:
        print(f"Error fetching frame: {e}")
    return None


async def main():
    """프레임을 주기적으로 가져와 화면에 표시."""
    async with aiohttp.ClientSession() as session:
        while True:
            frame = await fetch_frame(session)
            if frame is not None:
                # 프레임 화면에 표시
                cv2.imshow("ESP32-CAM Stream", frame)

            # 'q' 키로 종료
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cv2.destroyAllWindows()


if __name__ == "__main__":
    asyncio.run(main())
