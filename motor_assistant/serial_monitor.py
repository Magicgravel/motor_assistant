"""
串口通信监听工具
实时捕获、解析和记录舵机与上位机的通信数据
"""
import time
import threading
import json
from pathlib import Path
from datetime import datetime
from collections import deque
from dataclasses import dataclass, asdict, field
from typing import Deque, Callable, Optional

import serial
import serial.tools.list_ports

from .protocol import (
    pack_command, unpack_response, crc32_core,
    CMD_HEAD, RSP_HEAD, CMD_LEN, RSP_LEN, BAUD_RATE,
    TOR_SCALE, SPD_SCALE, POS_SCALE, decode_errors
)


# ─── 数据结构 ──────────────────────────────────────────────────────────────

@dataclass
class SerialFrame:
    """单条通信帧"""
    timestamp: str              # 时间戳 HH:MM:SS.mmm
    direction: str              # "TX" | "RX"
    data: bytes                 # 原始数据
    length: int                 # 数据长度
    hex_str: str                # 十六进制显示
    
    # 解析字段
    is_valid: bool = False      # 帧有效性
    frame_type: str = ""        # "CMD" | "RSP" | "UNKNOWN"
    motor_id: int = 0
    mode: int = 0               # 0=锁定, 1=FOC
    crc_ok: bool = False
    error_msg: str = ""         # 错误信息
    
    # 解析的参数（仅对有效帧有效）
    parsed_data: dict = field(default_factory=dict)

    def __repr__(self):
        return (
            f"[{self.timestamp}] {self.direction} {self.frame_type} "
            f"ID={self.motor_id} {self.length}B {self.hex_str[:50]}"
        )


@dataclass
class MonitorStats:
    """监听统计信息"""
    total_frames: int = 0       # 总帧数
    tx_count: int = 0           # 发送帧数
    rx_count: int = 0           # 接收帧数
    valid_count: int = 0        # 有效帧数
    error_count: int = 0        # 错误帧数
    crc_fail_count: int = 0     # CRC 失败数
    start_time: str = ""        # 开始时间
    elapsed: float = 0.0        # 已用时间（秒）


# ─── 主类 ──────────────────────────────────────────────────────────────────

class SerialMonitor:
    """
    串口监听工具
    
    用法:
        monitor = SerialMonitor()
        monitor.start_monitoring("/dev/ttyUSB0", on_frame_captured=print)
        time.sleep(10)
        monitor.stop_monitoring()
        monitor.export_log("communication.json")
    """
    
    def __init__(self, max_frames: int = 1000, echo_mode: bool = True):
        """
        初始化监听器
        
        Args:
            max_frames: 最多保存多少条帧记录
            echo_mode: 是否启用 echo 模式（1-Wire 单总线）
        """
        self._serial: Optional[serial.Serial] = None
        self._port: str = ""
        self._baudrate: int = BAUD_RATE
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()
        
        self._frames: Deque[SerialFrame] = deque(maxlen=max_frames)
        self._stats = MonitorStats()
        self._echo_mode = echo_mode
        
        # 回调函数
        self._on_frame: Optional[Callable[[SerialFrame], None]] = None
        self._on_error: Optional[Callable[[str], None]] = None
    
    # ── 生命周期控制 ────────────────────────────────────────

    def start_monitoring(
        self, 
        port: str,
        baudrate: int = BAUD_RATE,
        echo_mode: bool = True,
        on_frame_captured: Optional[Callable] = None,
        on_error: Optional[Callable] = None,
    ) -> bool:
        """
        启动监听
        
        Args:
            port: 串口号 (e.g. /dev/ttyUSB0 或 COM3)
            baudrate: 波特率，默认 6000000
            echo_mode: 是否需要跳过 echo（1-Wire 单总线情况下为 True）
            on_frame_captured: 收到帧时的回调函数
            on_error: 出错时的回调函数
        
        Returns:
            True 成功，False 失败
        """
        if self._running:
            return False
        
        self._port = port
        self._baudrate = baudrate
        self._echo_mode = echo_mode
        self._on_frame = on_frame_captured
        self._on_error = on_error
        
        try:
            self._serial = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=8,
                parity=serial.PARITY_NONE,
                stopbits=1,
                timeout=0.1,
            )
            self._running = True
            self._stats = MonitorStats(start_time=self._now_str())
            
            self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
            self._thread.start()
            
            return True
        except Exception as e:
            self._emit_error(f"打开串口失败: {e}")
            return False
    
    def stop_monitoring(self, timeout: float = 2.0) -> bool:
        """
        停止监听
        
        Args:
            timeout: 等待线程退出的超时时间（秒）
        
        Returns:
            True 成功，False 超时
        """
        if not self._running:
            return True
        
        self._running = False
        
        if self._thread:
            self._thread.join(timeout=timeout)
            if self._thread.is_alive():
                self._emit_error("监听线程未能在规定时间内退出")
                return False
        
        if self._serial and self._serial.is_open:
            self._serial.close()
        
        self._stats.elapsed = time.time() - self._start_time
        return True
    
    def is_monitoring(self) -> bool:
        """检查是否正在监听"""
        return self._running
    
    # ── 数据访问 ────────────────────────────────────────

    def get_frames(self, count: Optional[int] = None) -> list[SerialFrame]:
        """获取最近的帧（最新的放在末尾）"""
        with self._lock:
            frames = list(self._frames)
            if count:
                return frames[-count:]
            return frames
    
    def get_stats(self) -> MonitorStats:
        """获取统计信息"""
        with self._lock:
            return MonitorStats(
                total_frames=self._stats.total_frames,
                tx_count=self._stats.tx_count,
                rx_count=self._stats.rx_count,
                valid_count=self._stats.valid_count,
                error_count=self._stats.error_count,
                crc_fail_count=self._stats.crc_fail_count,
                start_time=self._stats.start_time,
                elapsed=self._stats.elapsed,
            )
    
    def clear_frames(self):
        """清空记录"""
        with self._lock:
            self._frames.clear()
            self._stats = MonitorStats(start_time=self._now_str())
    
    # ── 数据导出 ────────────────────────────────────────

    def export_log(self, filepath: str, format: str = "json") -> bool:
        """
        导出通信日志
        
        Args:
            filepath: 输出文件路径
            format: 输出格式 ("json" 或 "txt")
        
        Returns:
            True 成功，False 失败
        """
        try:
            with self._lock:
                frames = list(self._frames)
                stats = self.get_stats()
            
            if format == "json":
                return self._export_json(filepath, frames, stats)
            elif format == "txt":
                return self._export_txt(filepath, frames, stats)
            else:
                self._emit_error(f"不支持的格式: {format}")
                return False
        
        except Exception as e:
            self._emit_error(f"导出失败: {e}")
            return False
    
    def _export_json(self, filepath: str, frames: list, stats: MonitorStats) -> bool:
        """导出为 JSON 格式"""
        output = {
            "metadata": {
                "port": self._port,
                "baudrate": self._baudrate,
                "echo_mode": self._echo_mode,
                "start_time": stats.start_time,
                "stats": asdict(stats),
            },
            "frames": [
                {
                    **asdict(frame),
                    "data": frame.data.hex(),  # 转为十六进制字符串
                    "parsed_data": frame.parsed_data,
                }
                for frame in frames
            ]
        }
        
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        return True
    
    def _export_txt(self, filepath: str, frames: list, stats: MonitorStats) -> bool:
        """导出为纯文本格式"""
        path = Path(filepath)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(path, 'w', encoding='utf-8') as f:
            f.write("=" * 80 + "\n")
            f.write(f"舵机通信监听日志\n")
            f.write("=" * 80 + "\n\n")
            
            # 统计信息
            f.write("[统计信息]\n")
            f.write(f"  开始时间: {stats.start_time}\n")
            f.write(f"  总帧数: {stats.total_frames}\n")
            f.write(f"  发送: {stats.tx_count}, 接收: {stats.rx_count}\n")
            f.write(f"  有效: {stats.valid_count}, 错误: {stats.error_count}\n")
            f.write(f"  CRC失败: {stats.crc_fail_count}\n")
            f.write(f"  端口: {self._port} @ {self._baudrate} bps\n\n")
            
            # 帧数据
            f.write("[通信记录]\n")
            for frame in frames:
                f.write(f"{frame}\n")
                if frame.error_msg:
                    f.write(f"  错误: {frame.error_msg}\n")
                if frame.parsed_data:
                    f.write("  解析数据:\n")
                    for key, val in frame.parsed_data.items():
                        f.write(f"    {key}: {val}\n")
                f.write("\n")
        
        return True
    
    # ── 内部监听循环 ────────────────────────────────────────

    def _monitor_loop(self):
        """主监听循环在单独线程中运行"""
        self._start_time = time.time()
        
        try:
            while self._running:
                try:
                    # 尝试读取潜在帧
                    self._try_read_frame()
                except Exception as e:
                    self._emit_error(f"监听异常: {e}")
                    time.sleep(0.01)
        finally:
            self._running = False
    
    def _try_read_frame(self):
        """尝试从串口读取一个完整帧"""
        if not self._serial or not self._serial.is_open:
            time.sleep(0.01)
            return
        
        # 尝试读取可能是命令或响应的数据
        byte = self._serial.read(1)
        if not byte:
            return
        
        # 检查帧头
        if byte == b'\xFE':
            # 可能是命令帧 (0xFE 0xEE)
            byte2 = self._serial.read(1)
            if byte2 == b'\xEE':
                # 读完整个命令 (20B)
                rest = self._serial.read(CMD_LEN - 2)
                if len(rest) == (CMD_LEN - 2):
                    data = byte + byte2 + rest
                    self._process_rx_frame(data, is_tx=True)
            else:
                # 不是命令帧头，重新处理第二个字节
                if byte2 == b'\xFC':
                    byte = byte2
        
        if byte == b'\xFC':
            # 可能是响应帧 (0xFC 0xEE)
            byte2 = self._serial.read(1)
            if byte2 == b'\xEE':
                # 读完整个响应 (26B)
                rest = self._serial.read(RSP_LEN - 2)
                if len(rest) == (RSP_LEN - 2):
                    data = byte + byte2 + rest
                    self._process_rx_frame(data, is_tx=False)
    
    def _process_rx_frame(self, data: bytes, is_tx: bool):
        """处理接收到的帧"""
        frame = SerialFrame(
            timestamp=self._now_str(),
            direction="TX" if is_tx else "RX",
            data=data,
            length=len(data),
            hex_str=data.hex(' ').upper(),
        )
        
        # 解析帧
        if is_tx and len(data) == CMD_LEN:
            self._parse_command(frame)
        elif not is_tx and len(data) == RSP_LEN:
            self._parse_response(frame)
        else:
            frame.error_msg = f"长度不符 (期望 {CMD_LEN if is_tx else RSP_LEN})"
        
        # 记录统计
        with self._lock:
            self._frames.append(frame)
            self._stats.total_frames += 1
            if is_tx:
                self._stats.tx_count += 1
            else:
                self._stats.rx_count += 1
            
            if frame.is_valid:
                self._stats.valid_count += 1
            else:
                self._stats.error_count += 1
            
            if not frame.crc_ok:
                self._stats.crc_fail_count += 1
        
        # 回调
        if self._on_frame:
            self._on_frame(frame)
    
    def _parse_command(self, frame: SerialFrame):
        """解析控制命令帧"""
        data = frame.data
        if data[0:2] != CMD_HEAD:
            frame.frame_type = "UNKNOWN"
            frame.error_msg = f"帧头错误 (0x{data[0]:02X} 0x{data[1]:02X})"
            return
        
        frame.frame_type = "CMD"
        frame.is_valid = True
        
        # 解析字段
        id_byte = data[2]
        frame.motor_id = id_byte & 0x0F
        frame.mode = (id_byte >> 4) & 0x07
        timeout = (id_byte >> 7) & 0x01
        
        # CRC 验证
        crc_data = data[0:16]
        calc_crc = crc32_core(crc_data)
        recv_crc = int.from_bytes(data[16:20], byteorder='little')
        frame.crc_ok = (calc_crc == recv_crc)
        
        if not frame.crc_ok:
            frame.error_msg = f"CRC 校验失败 (期望 0x{calc_crc:08X}, 实际 0x{recv_crc:08X})"
        
        # 解析参数
        import struct
        tor_raw = struct.unpack_from('<h', data, 4)[0]
        spd_raw = struct.unpack_from('<h', data, 6)[0]
        pos_raw = struct.unpack_from('<i', data, 8)[0]
        kpos_raw = struct.unpack_from('<h', data, 12)[0]
        kspd_raw = struct.unpack_from('<h', data, 14)[0]
        
        frame.parsed_data = {
            "motor_id": frame.motor_id,
            "mode": ["锁定", "FOC"][frame.mode] if frame.mode < 2 else f"未知({frame.mode})",
            "timeout": "启用" if timeout else "禁用",
            "torque_Nm": tor_raw / TOR_SCALE,
            "speed_rad/s": spd_raw / SPD_SCALE,
            "position_rad": pos_raw / POS_SCALE,
            "k_pos_Nm/rad": kpos_raw / 1280000,
            "k_spd_Nm/rad/s": kspd_raw / 128000000,
        }
    
    def _parse_response(self, frame: SerialFrame):
        """解析舵机返回帧"""
        data = frame.data
        if data[0:2] != RSP_HEAD:
            frame.frame_type = "UNKNOWN"
            frame.error_msg = f"帧头错误 (0x{data[0]:02X} 0x{data[1]:02X})"
            return
        
        frame.frame_type = "RSP"
        frame.is_valid = True
        
        # 解析字段
        mode_byte = data[2]
        frame.motor_id = mode_byte & 0x0F
        frame.mode = (mode_byte >> 4) & 0x07
        timeout = (mode_byte >> 7) & 0x01
        
        # CRC 验证（帧头不参与）
        crc_data = data[2:22]
        calc_crc = crc32_core(crc_data)
        recv_crc = int.from_bytes(data[22:26], byteorder='little')
        frame.crc_ok = (calc_crc == recv_crc)
        
        if not frame.crc_ok:
            frame.error_msg = f"CRC 校验失败"
        
        # 解析参数
        import struct
        temp = struct.unpack_from('<b', data, 3)[0]
        sensor = data[4]
        vol = data[5]
        tor_raw = struct.unpack_from('<h', data, 6)[0]
        spd_raw = struct.unpack_from('<h', data, 8)[0]
        pos_raw = struct.unpack_from('<i', data, 10)[0]
        merror = struct.unpack_from('<I', data, 14)[0]
        word16 = struct.unpack_from('<H', data, 18)[0]
        out_pos = word16 & 0x1FFF
        ex_flag = (word16 >> 13) & 0x07
        
        error_list = decode_errors(merror, lang="zh") if merror else []
        
        frame.parsed_data = {
            "motor_id": frame.motor_id,
            "mode": ["锁定", "FOC"][frame.mode] if frame.mode < 2 else f"未知({frame.mode})",
            "shell_temp_C": temp,
            "winding_temp_C": sensor,
            "voltage_V": vol / 2.0,  # 255 = 127.5V
            "torque_Nm": tor_raw / TOR_SCALE,
            "speed_rad/s": spd_raw / SPD_SCALE,
            "position_rad": pos_raw / POS_SCALE,
            "error_code": f"0x{merror:08X}",
            "error_details": error_list,
            "output_position_circle": out_pos / (2 ** 13),
            "warning_flag": ex_flag,
        }
    
    # ── 工具函数 ────────────────────────────────────────

    def _now_str(self) -> str:
        """获取当前时间字符串"""
        return datetime.now().strftime("%H:%M:%S.%f")[:-3]
    
    def _emit_error(self, msg: str):
        """发出错误"""
        if self._on_error:
            self._on_error(msg)
