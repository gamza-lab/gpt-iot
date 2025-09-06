import serial
import serial.tools.list_ports
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class RCCarController:
    def __init__(self, serial_port=None):
        self.serial_port = serial_port
        self.ser = None

    def list_ports(self):
        """사용 가능한 시리얼 포트 목록 출력"""
        print("\n=== 사용 가능한 시리얼 포트 ===")
        ports = serial.tools.list_ports.comports()
        for i, port in enumerate(ports):
            print(f"{i+1}. {port.device} - {port.description}")
        return ports

    def auto_connect(self):
        """자동으로 마이크로비트 포트 찾아서 연결"""
        ports = serial.tools.list_ports.comports()
        microbit_ports = []
        
        for port in ports:
            # 마이크로비트 관련 키워드 찾기
            if any(keyword in port.description.lower() for keyword in ['microbit', 'micro:bit', 'usb', 'serial']):
                microbit_ports.append(port.device)
        
        if not microbit_ports:
            print("마이크로비트 포트를 찾을 수 없습니다.")
            self.list_ports()
            return False
        
        # 첫 번째 포트로 연결 시도
        for port in microbit_ports:
            print(f"포트 연결 시도: {port}")
            if self.connect_to_port(port):
                return True
        
        return False

    def connect_to_port(self, port):
        """특정 포트로 연결 시도"""
        try:
            self.ser = serial.Serial(
                port=port,
                baudrate=115200,
                timeout=1,
                write_timeout=1
            )
            time.sleep(2)  # 연결 안정화 대기
            self.serial_port = port
            logger.info(f"마이크로비트 연결 성공: {port}")
            return True
        except Exception as e:
            logger.error(f"포트 {port} 연결 실패: {e}")
            return False

    def connect(self):
        """마이크로비트에 연결"""
        if self.serial_port:
            # 지정된 포트로 연결
            return self.connect_to_port(self.serial_port)
        else:
            # 자동 연결
            return self.auto_connect()

    def disconnect(self):
        """연결 해제"""
        if self.ser and self.ser.is_open:
            self.ser.close()
            logger.info("연결 해제됨")

    def send_command(self, command):
        """명령 전송 (디버깅 강화)"""
        if self.ser and self.ser.is_open:
            try:
                # 명령 전송
                cmd = f"{command}\n"
                print(f"📤 전송할 명령: '{command}'")
                print(f"📤 전송할 바이트: {cmd.encode()}")
                
                bytes_written = self.ser.write(cmd.encode())
                self.ser.flush()  # 버퍼 비우기
                
                print(f"✅ 전송 완료: {bytes_written} bytes")
                
                # 짧은 대기 후 시리얼 버퍼 상태 확인
                time.sleep(0.1)
                if self.ser.in_waiting > 0:
                    response = self.ser.read(self.ser.in_waiting).decode()
                    print(f"📨 마이크로비트 응답: '{response}'")
                
                logger.info(f"명령 전송 성공: '{command}' ({bytes_written} bytes)")
                return True
                
            except Exception as e:
                print(f"❌ 전송 실패: {e}")
                logger.error(f"명령 전송 실패: {e}")
                return False
        else:
            print("❌ 시리얼 포트가 연결되지 않음")
            logger.warning("시리얼 포트가 연결되지 않음")
            return False

    def test_connection(self):
        """6방향 연결 테스트 (개선된 버전)"""
        print("="*50)
        print("🔧 6방향 연결 테스트 시작")
        print("="*50)
        
        if not (self.ser and self.ser.is_open):
            print("❌ 연결되지 않음")
            return
        
        commands = [
            "forward", 
            "left-forward", 
            "right-forward", 
            "backward", 
            "left-backward", 
            "right-backward", 
            "stop"
        ]
        
        for i, cmd in enumerate(commands):
            print(f"\n[{i+1}/{len(commands)}] 테스트: {cmd}")
            success = self.send_command(cmd)
            if success:
                print(f"  ✅ '{cmd}' 전송 완료")
            else:
                print(f"  ❌ '{cmd}' 전송 실패")
            
            print("  ⏳ 2초 대기...")
            time.sleep(2)
        
        print("\n" + "="*50)
        print("🎉 연결 테스트 완료")
        print("="*50)

    def connection_info(self):
        """연결 정보 출력"""
        if self.ser and self.ser.is_open:
            print(f"\n📡 연결 정보:")
            print(f"  포트: {self.serial_port}")
            print(f"  상태: 연결됨")
            print(f"  보드레이트: {self.ser.baudrate}")
            print(f"  타임아웃: {self.ser.timeout}")
            print(f"  쓰기 타임아웃: {self.ser.write_timeout}")
        else:
            print("\n📡 연결 정보: 연결되지 않음")

    def quick_test(self):
        """빠른 테스트 (단일 명령)"""
        print("🚀 빠른 테스트 시작")
        test_cmd = "forward"
        success = self.send_command(test_cmd)
        if success:
            print(f"✅ 테스트 성공: '{test_cmd}' 전송됨")
        else:
            print(f"❌ 테스트 실패: '{test_cmd}' 전송 실패")
        return success
