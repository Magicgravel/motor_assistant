"""
串口通信工作线程（PyQt5 QThread）
负责异步发送和接收舵机数据包
"""
import time
import threading
from PyQt5.QtCore import QThread, pyqtSignal, QMutex
import serial
import serial.tools.list_ports

from .protocol import pack_command, unpack_response, MotorState

CMD_LEN = 20   # 命令长度（字节）
RSP_LEN = 26   # 返回数据长度（字节）
# 注意：1-Wire 单总线：发送的 CMD_LEN 字节会先作为 echo 回到 RX，
# 必须先丢弃这部分 echo，再读取舵机的真实响应。


def list_ports() -> list[str]:
    """列出所有可用串口"""
    return [p.device for p in serial.tools.list_ports.comports()]


def list_port_infos() -> list[dict[str, object]]:
    """列出所有串口及其硬件标识信息"""
    infos: list[dict[str, object]] = []
    for p in serial.tools.list_ports.comports():
        infos.append({
            "device": p.device,
            "description": p.description,
            "hwid": p.hwid,
            "vid": p.vid,
            "pid": p.pid,
            "serial_number": p.serial_number,
            "location": p.location,
            "manufacturer": p.manufacturer,
            "product": p.product,
            "interface": getattr(p, "interface", None),
        })
    return infos


class SerialWorker(QThread):
    """
    串口工作线程信号:
      data_received(MotorState)  — 收到有效返回数据
      log_message(str, str)      — (level, message) 日志消息
      error_occurred(str)        — 错误消息
    """
    data_received = pyqtSignal(object)   # MotorState
    log_message   = pyqtSignal(str, str) # level, text
    error_occurred = pyqtSignal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._ser: serial.Serial | None = None
        self._mutex = QMutex()
        self._running = False
        self._auto_send = False
        self._auto_interval = 0.02  # 50 Hz default
        self._pending_cmd: bytes | None = None
        self._echo_mode = False  # True=单总线需丢弃 echo; False=半双工无 echo
        self._io_lock = threading.Lock()

    # ── 串口控制 ────────────────────────────────────────────

    def open_port(self, port: str, baudrate: int = 6_000_000) -> bool:
        try:
            self._ser = serial.Serial(
                port=port,
                baudrate=baudrate,
                bytesize=8,
                parity=serial.PARITY_NONE,
                stopbits=1,
                timeout=0.1,   # 100 ms：足够等待 echo(20B) + 响应(26B)
            )
            self._running = True
            if not self.isRunning():
                self.start()
            return True
        except Exception as e:
            self.error_occurred.emit(str(e))
            return False

    def close_port(self):
        self._running = False
        self._auto_send = False
        self.wait(500)
        if self._ser and self._ser.is_open:
            self._ser.close()
        self._ser = None

    def is_open(self) -> bool:
        return self._ser is not None and self._ser.is_open

    # ── 发送控制 ────────────────────────────────────────────

    def send_command(self, cmd: bytes):
        """外部调用: 将命令放入待发队列（线程安全）"""
        self._mutex.lock()
        self._pending_cmd = cmd
        self._mutex.unlock()

    def set_auto_send(self, enabled: bool, freq_hz: float = 50.0):
        self._auto_interval = 1.0 / max(1.0, freq_hz)
        self._auto_send = enabled

    def set_echo_mode(self, enabled: bool):
        """True: 1-Wire 单总线（先丢弃 echo）; False: 普通半双工（无 echo）"""
        self._echo_mode = enabled

    def probe_servo(self, cmd: bytes) -> MotorState | None:
        """同步发送一次命令并等待响应，用于连接后的设备确认。"""
        if not self.is_open():
            return None
        try:
            with self._io_lock:
                return self._exchange_command(cmd)
        except Exception as e:
            self.error_occurred.emit(str(e))
            return None

    # ── 工作循环 ────────────────────────────────────────────

    def run(self):
        last_auto = 0.0
        last_cmd: bytes | None = None

        while self._running:
            if not self.is_open():
                time.sleep(0.01)
                continue

            # 取出待发命令
            self._mutex.lock()
            cmd = self._pending_cmd
            self._pending_cmd = None
            self._mutex.unlock()

            if cmd is not None:
                last_cmd = cmd
                self._do_send_recv(cmd)
            elif self._auto_send and last_cmd is not None:
                now = time.monotonic()
                if now - last_auto >= self._auto_interval:
                    last_auto = now
                    self._do_send_recv(last_cmd)
            else:
                time.sleep(0.005)

    def _do_send_recv(self, cmd: bytes):
        try:
            with self._io_lock:
                state = self._exchange_command(cmd)
            if state is None:
                return
            self.data_received.emit(state)

        except Exception as e:
            self.error_occurred.emit(str(e))

    def _exchange_command(self, cmd: bytes) -> MotorState | None:
        # 广播模式 (id=15) 不等待返回
        motor_id = cmd[2] & 0x0F
        broadcast = (motor_id == 15)

        self._ser.reset_input_buffer()
        self._ser.write(cmd)
        hex_str = cmd.hex(' ').upper()
        self.log_message.emit("TX", hex_str)

        if broadcast:
            return None

        raw = b""

        if self._echo_mode:
            # 自动识别首包：部分 1-Wire 适配器会透传 echo(FE EE...)，部分不会。
            first2 = self._ser.read(2)
            if len(first2) < 2:
                self.log_message.emit("WARN", "响应超时，未收到帧头")
                return None

            if first2 == b"\xFE\xEE":
                # 收到 echo：继续读完剩余 18B，再读真实响应 26B
                echo_rest = self._ser.read(CMD_LEN - 2)
                if len(echo_rest) < (CMD_LEN - 2):
                    self.log_message.emit("WARN", "echo 短帧，丢弃本次数据")
                    return None
                echo = first2 + echo_rest
                if echo != cmd:
                    self.log_message.emit("WARN",
                        f"echo 不匹配 实际={echo.hex(' ').upper()[:29]}...")
                raw = self._ser.read(RSP_LEN)
            elif first2 == b"\xFC\xEE":
                # 适配器无 echo：首包就是响应
                self.log_message.emit("INFO", "检测到无 echo 适配器，直接读取响应")
                raw = first2 + self._ser.read(RSP_LEN - 2)
            else:
                # 未知头，尝试继续拼满 26B 作为诊断
                raw = first2 + self._ser.read(RSP_LEN - 2)
                self.log_message.emit("WARN",
                    f"未知帧头 {first2.hex(' ').upper()}，按响应尝试解析")
        else:
            # 关闭回声模式：直接读响应
            raw = self._ser.read(RSP_LEN)

        if len(raw) == 0:
            self.log_message.emit("WARN", "响应超时，未收到任何数据")
            return None
        if len(raw) < RSP_LEN:
            self.log_message.emit("WARN",
                f"响应短帧 {len(raw)}/{RSP_LEN}B: {raw.hex(' ').upper()}")
            return None

        self.log_message.emit("RX", f"[{len(raw)}B] {raw.hex(' ').upper()}")

        state = unpack_response(raw)
        if not state.valid:
            self.log_message.emit("WARN",
                f"帧头错误 (期望 FC EE, 实际 {raw[0]:02X} {raw[1]:02X})")
            return None
        if not state.crc_ok:
            self.log_message.emit("WARN", "CRC 校验失败，数据可能受损")
        return state
