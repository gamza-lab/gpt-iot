import asyncio
import serial
import serial.tools.list_ports
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MicrobitController:
    def __init__(self, serial_port=None, baudrate=115200):
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.ser = None
        self.connected = False
        self.current_command = None
        self.command_queue = asyncio.Queue()
        self.command_task = None

        self.command_map = {
            "forward": "forward",
            "backward": "backward",
            "stop": "stop",
            "left-forward": "left-forward",
            "right-forward": "right-forward",
            "left-backward": "left-backward",
            "right-backward": "right-backward"
        }

    async def connect(self):
        try:
            if self.serial_port is None:
                self.serial_port = await self._find_microbit_port()

            if not self.serial_port:
                logger.error("마이크로비트를 찾을 수 없습니다.")
                return False

            logger.info(f"마이크로비트 연결 시도: {self.serial_port}")
            self.ser = serial.Serial(
                port=self.serial_port,
                baudrate=self.baudrate,
                timeout=1,
                write_timeout=1
            )

            await asyncio.sleep(2)
            self.ser.reset_input_buffer()
            await self._send_raw_command("test")
            await asyncio.sleep(0.5)

            if self.ser.in_waiting:
                response = self._read_response()
                logger.info(f"마이크로비트 응답: {response}")

            self.command_task = asyncio.create_task(self._process_commands())
            self.connected = True
            logger.info("마이크로비트 연결 성공")
            return True

        except Exception as e:
            logger.error(f"마이크로비트 연결 오류: {e}")
            if self.ser:
                self.ser.close()
                self.ser = None
            self.connected = False
            return False

    async def disconnect(self):
        if self.command_task:
            self.command_task.cancel()
            try:
                await self.command_task
            except asyncio.CancelledError:
                pass

        if self.connected:
            await self._send_raw_command("stop")

        if self.ser:
            self.ser.close()
            self.ser = None
        self.connected = False
        logger.info("마이크로비트 연결 해제")

    async def send_commands(self, command):
        if not self.connected:
            logger.warning("마이크로비트가 연결되어 있지 않습니다.")
            return

        if command in self.command_map:
            mapped_command = self.command_map[command]
            if mapped_command != self.current_command:
                await self.command_queue.put(mapped_command)
        else:
            logger.warning(f"알 수 없는 명령: {command}")

    async def _process_commands(self):
        try:
            while True:
                command = await self.command_queue.get()
                await self._send_raw_command(command)
                self.current_command = command
                self.command_queue.task_done()
                await asyncio.sleep(0.3)
        except asyncio.CancelledError:
            logger.info("명령 처리 태스크 취소")
            raise

    async def _send_raw_command(self, command):
        if not self.ser or not self.ser.is_open:
            logger.warning("시리얼 포트가 열려있지 않습니다.")
            return

        try:
            self.ser.reset_input_buffer()
            self.ser.write(f"{command}\n".encode())
            logger.debug(f"명령 전송: {command}")
            await asyncio.sleep(0.2)
        except Exception as e:
            logger.error(f"명령 전송 오류: {e}")

    async def _find_microbit_port(self):
        ports = list(serial.tools.list_ports.comports())
        for port in ports:
            if any(id in port.description.lower() for id in ["microbit", "mbed", "usb serial"]):
                return port.device
        for port in ports:
            if "usbmodem" in port.device.lower():
                return port.device
        return None
