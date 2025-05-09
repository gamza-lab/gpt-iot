#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
마이크로비트 컨트롤러 - 마이크로비트 마스터를 통해 RC카(슬레이브)를 제어하는 모듈
"""

import asyncio
import serial
import serial.tools.list_ports
import time
import logging

# 로깅 설정
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MicrobitController:
    def __init__(self, serial_port=None, baudrate=115200):
        """
        마이크로비트 컨트롤러 초기화
        
        Args:
            serial_port (str, optional): 시리얼 포트 이름 (자동 감지 사용 시 None)
            baudrate (int): 통신 속도 (기본값: 115200)
        """
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.ser = None
        self.connected = False
        self.current_command = None
        self.command_queue = asyncio.Queue()
        self.command_task = None
        
        # 명령어 매핑
        self.command_map = {
            "forward": "forward",
            "backward": "backward",
            "left": "left",
            "right": "right",
            "stop": "stop",
            "left-forward": "left-forward",
            "right-forward": "right-forward",
            "left-backward": "left-backward",
            "right-backward": "right-backward"
        }
        
    async def connect(self):
        """
        마이크로비트 연결
        
        Returns:
            bool: 연결 성공 여부
        """
        try:
            # 시리얼 포트가 지정되지 않은 경우 자동 감지
            if self.serial_port is None:
                self.serial_port = await self._find_microbit_port()
                
            if not self.serial_port:
                logger.error("마이크로비트를 찾을 수 없습니다.")
                return False
                
            logger.info(f"마이크로비트 연결 시도: {self.serial_port}")
            
            # 시리얼 포트 연결
            self.ser = serial.Serial(
                port=self.serial_port,
                baudrate=self.baudrate,
                timeout=1,
                write_timeout=1
            )
            
            # 초기화 대기
            await asyncio.sleep(2)
            
            # 연결 테스트
            await self._send_raw_command("test")
            
            # 응답 대기
            await asyncio.sleep(0.1)
            
            if self.ser.in_waiting:
                response = self.ser.readline().decode().strip()
                logger.info(f"마이크로비트 응답: {response}")
                
            # 명령 처리 태스크 시작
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
        """마이크로비트 연결 해제"""
        if self.command_task:
            self.command_task.cancel()
            try:
                await self.command_task
            except asyncio.CancelledError:
                pass
                
        # 정지 명령 전송
        if self.connected:
            await self._send_raw_command("stop")
            
        if self.ser:
            self.ser.close()
            self.ser = None
        self.connected = False
        logger.info("마이크로비트 연결 해제")
        
    async def send_commands(self, command):
        """
        RC카에 명령 전송
        
        Args:
            command (str): 제어 명령 (forward, backward, left, right, stop 등)
        """
        if not self.connected:
            logger.warning("마이크로비트가 연결되어 있지 않습니다.")
            return
            
        # 명령어 매핑
        if command in self.command_map:
            mapped_command = self.command_map[command]
            
            # 명령어가 현재 명령과 다른 경우에만 큐에 추가
            if mapped_command != self.current_command:
                await self.command_queue.put(mapped_command)
        else:
            logger.warning(f"알 수 없는 명령: {command}")
            
    async def _process_commands(self):
        """명령 처리 태스크"""
        try:
            while True:
                # 큐에서 명령 가져오기
                command = await self.command_queue.get()
                
                # 명령 전송
                await self._send_raw_command(command)
                self.current_command = command
                
                # 큐 작업 완료 표시
                self.command_queue.task_done()
                
                # 명령 전송 간격
                await asyncio.sleep(0.1)
                
        except asyncio.CancelledError:
            logger.info("명령 처리 태스크 취소")
            raise
            
    async def _send_raw_command(self, command):
        """
        시리얼 포트를 통해 원시 명령 전송
        
        Args:
            command (str): 전송할 명령
        """
        if not self.ser or not self.ser.is_open:
            logger.warning("시리얼 포트가 열려있지 않습니다.")
            return
            
        try:
            # 명령 전송
            cmd_str = f"{command}\n"
            self.ser.write(cmd_str.encode())
            
            # 로그
            logger.debug(f"명령 전송: {command}")
            
        except Exception as e:
            logger.error(f"명령 전송 오류: {e}")
            
    async def _find_microbit_port(self):
        """
        마이크로비트 시리얼 포트 자동 감지
        
        Returns:
            str: 감지된 시리얼 포트 (감지 실패 시 None)
        """
        ports = list(serial.tools.list_ports.comports())
        
        for port in ports:
            # 마이크로비트 관련 식별자
            if any(id in port.description.lower() for id in ["microbit", "mbed", "usb serial"]):
                return port.device
                
        # MacOS에서 일반적인 마이크로비트 포트 패턴
        for port in ports:
            if "usbmodem" in port.device.lower():
                return port.device
                
        return None
        
    async def get_status(self):
        """
        마이크로비트 상태 확인
        
        Returns:
            dict: 마이크로비트 상태 정보
        """
        if not self.connected:
            return {"connected": False}
            
        try:
            # 상태 요청 명령 전송
            await self._send_raw_command("status")
            
            # 응답 대기
            await asyncio.sleep(0.1)
            
            if self.ser.in_waiting:
                response = self.ser.readline().decode().strip()
                logger.debug(f"상태 응답: {response}")
                
                try:
                    # JSON 응답 파싱 (마이크로비트가 JSON 형식으로 응답하는 경우)
                    import json
                    status = json.loads(response)
                    status["connected"] = True
                    return status
                except:
                    # 일반 텍스트 응답
                    return {
                        "connected": True,
                        "current_command": self.current_command,
                        "response": response
                    }
            
            return {
                "connected": True,
                "current_command": self.current_command
            }
            
        except Exception as e:
            logger.error(f"상태 확인 오류: {e}")
            return {"connected": True, "error": str(e)}

# 테스트 코드
if __name__ == "__main__":
    async def test():
        controller = MicrobitController()
        
        try:
            # 연결
            if await controller.connect():
                print("마이크로비트 연결 성공")
                
                # 기본 명령 테스트
                commands = ["forward", "left", "right", "backward", "stop"]
                
                for cmd in commands:
                    print(f"\n명령 전송: {cmd}")
                    await controller.send_commands(cmd)
                    
                    # 상태 확인
                    status = await controller.get_status()
                    print(f"상태: {status}")
                    
                    # 잠시 대기
                    await asyncio.sleep(1)
                    
                print("\n테스트 완료")
            else:
                print("마이크로비트 연결 실패")
                
        finally:
            # 연결 해제
            await controller.disconnect()
    
    asyncio.run(test()) 