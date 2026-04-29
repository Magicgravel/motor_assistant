"""
舵机通信协议封装
J288/S288 Servo Protocol: 6.0 Mbps, 1-Wire, 8N1
Command: 20 bytes, Response: 26 bytes
"""
import struct
import math


# ─── CRC32 ─────────────────────────────────────────────────────────────────

def crc32_core(data: bytes) -> int:
    """CRC32 校验，与 C 实现完全一致（按 uint32 数组处理）"""
    # 补齐到 4 字节倍数
    padded = data + b'\x00' * ((4 - len(data) % 4) % 4)
    crc = 0xFFFFFFFF
    poly = 0x04C11DB7
    n = len(padded) // 4
    for i in range(n):
        word = struct.unpack_from('<I', padded, i * 4)[0]
        for bit in range(32):
            xbit = (word >> (31 - bit)) & 1
            if crc & 0x80000000:
                crc = ((crc << 1) & 0xFFFFFFFF) ^ poly
            else:
                crc = (crc << 1) & 0xFFFFFFFF
            if xbit:
                crc ^= poly
    return crc


# ─── 单位换算常量 ──────────────────────────────────────────────────────────

GEAR_RATIO    = 288.35          # 减速比（转子端 → 输出端）
TOR_SCALE     = 256000          # 扭矩：256000 = 1 N·m
SPD_SCALE     = 2.56 / (2 * math.pi)  # 速度：2.56/(2π) = 1 rad/s
POS_SCALE     = 32768 / (2 * math.pi) # 位置：32768/(2π) = 1 rad
KPOS_SCALE    = 1280000         # 刚度：1280000 = 1 N·m/rad
KSPD_SCALE    = 128000000       # 阻尼：128000000 = 1 N·m/(rad/s)
VOL_SCALE     = 255 / 127.5     # 电压：255 = 127.5 V

BAUD_RATE     = 6_000_000       # 6.0 Mbps
CMD_HEAD      = bytes([0xFE, 0xEE])
RSP_HEAD      = bytes([0xFC, 0xEE])
CMD_LEN       = 20              # 命令帧长度（字节）
RSP_LEN       = 26              # 响应帧长度（字节）


# ─── 打包控制命令 ──────────────────────────────────────────────────────────

def pack_command(
    motor_id: int,
    mode: int,        # 0=锁定, 1=FOC 闭环
    timeout: int,     # 0=禁用超时, 1=启用超时
    tor_des: float,   # 期望扭矩 N·m（转子端）
    spd_des: float,   # 期望速度 rad/s（转子端）
    pos_des: float,   # 期望位置 rad（转子端）
    k_pos: float,     # 刚度 N·m/rad
    k_spd: float,     # 阻尼 N·m/(rad/s)
) -> bytes:
    """
    封装 20 字节控制命令，自动计算 CRC32。

    字节布局:
      [0-1]   帧头 0xFE 0xEE
      [2]     id(4bit) | status(3bit) | timeout(1bit)
      [3]     reserved
      [4-5]   tor_des  int16  little-endian
      [6-7]   spd_des  int16  little-endian
      [8-11]  pos_des  int32  little-endian
      [12-13] k_pos    int16  little-endian
      [14-15] k_spd    int16  little-endian
      [16-19] CRC32    uint32 little-endian
    """
    id_field = (motor_id & 0x0F) | ((mode & 0x07) << 4) | ((timeout & 0x01) << 7)

    tor_raw = int(tor_des * TOR_SCALE)
    tor_raw = max(-32768, min(32767, tor_raw))

    spd_raw = int(spd_des * SPD_SCALE)
    spd_raw = max(-32768, min(32767, spd_raw))

    pos_raw = int(pos_des * POS_SCALE)
    pos_raw = max(-2147483648, min(2147483647, pos_raw))

    kpos_raw = int(k_pos * KPOS_SCALE)
    kpos_raw = max(0, min(32767, kpos_raw))

    kspd_raw = int(k_spd * KSPD_SCALE)
    kspd_raw = max(0, min(32767, kspd_raw))

    payload = struct.pack(
        '<2sBBhhi hh',
        CMD_HEAD,
        id_field,
        0,          # reserved
        tor_raw,
        spd_raw,
        pos_raw,
        kpos_raw,
        kspd_raw,
    )  # 16 bytes

    crc = crc32_core(payload)
    return payload + struct.pack('<I', crc)  # 20 bytes total


# ─── 解析返回数据 ──────────────────────────────────────────────────────────

class MotorState:
    """舵机返回状态"""
    def __init__(self):
        self.valid      = False
        self.motor_id   = 0
        self.mode       = 0       # 0=锁定, 1=FOC
        self.timeout    = 0
        self.temp       = 0       # 壳体温度 °C
        self.sensor     = 0       # 绕组温度 °C
        self.voltage    = 0.0     # 电压 V
        self.torque     = 0.0     # 转子扭矩 N·m
        self.speed      = 0.0     # 转子速度 rad/s
        self.position   = 0.0     # 转子位置 rad
        self.merror     = 0       # 错误码
        self.out_pos    = 0       # 输出端位置（圈数传感器）
        self.ex_flag    = 0       # 警告码
        self.crc_ok     = False

    def __repr__(self):
        return (
            f"MotorState(id={self.motor_id}, mode={self.mode}, "
            f"temp={self.temp}°C, vol={self.voltage:.1f}V, "
            f"torque={self.torque:.4f}Nm, speed={self.speed:.4f}rad/s, "
            f"pos={self.position:.4f}rad, err=0x{self.merror:08X})"
        )


def unpack_response(data: bytes) -> MotorState:
    """
    解析 26 字节舵机返回数据（不含 NoUse[2] 对齐字节）。

    字节布局（无 NoUse）:
      [0-1]   帧头 0xFC 0xEE（不参与 CRC）
      [2]     mode byte: id(4) | status(3) | timeout(1)
      [3]     temp  int8
      [4]     sensor uint8
      [5]     vol    uint8
      [6-7]   torque int16
      [8-9]   speed  int16
      [10-13] pos    int32
      [14-17] MError uint32
      [18-19] OutPos(13bit) | ExFlag(3bit)  uint16
      [20-21] res    uint16
      [22-25] CRC32  uint32
    """
    state = MotorState()
    if len(data) < 26:
        return state
    if data[0:2] != RSP_HEAD:
        return state

    # CRC 校验（帧头不参与，覆盖 [2..21]）
    crc_data = data[2:22]
    calc_crc = crc32_core(crc_data)
    recv_crc = struct.unpack_from('<I', data, 22)[0]
    state.crc_ok = (calc_crc == recv_crc)

    mode_byte = data[2]
    state.motor_id = mode_byte & 0x0F
    state.mode     = (mode_byte >> 4) & 0x07
    state.timeout  = (mode_byte >> 7) & 0x01

    state.temp    = struct.unpack_from('<b', data, 3)[0]
    state.sensor  = data[4]
    state.voltage = data[5] / VOL_SCALE

    state.torque   = struct.unpack_from('<h', data, 6)[0] / TOR_SCALE
    state.speed    = struct.unpack_from('<h', data, 8)[0] / SPD_SCALE
    state.position = struct.unpack_from('<i', data, 10)[0] / POS_SCALE
    state.merror   = struct.unpack_from('<I', data, 14)[0]

    word16 = struct.unpack_from('<H', data, 18)[0]
    state.out_pos  = word16 & 0x1FFF
    state.ex_flag  = (word16 >> 13) & 0x07

    state.valid = True
    return state


# ─── 故障码解析 ────────────────────────────────────────────────────────────

ERROR_BITS = {
    0:  ("过流",              "Overcurrent",                  "過電流"),
    1:  ("瞬态过压",          "Transient Overvoltage",         "瞬間過電圧"),
    2:  ("持续过压",          "Sustained Overvoltage",         "持続過電圧"),
    3:  ("欠压",              "Undervoltage",                  "低電圧"),
    4:  ("芯片过热",          "Chip Overheat",                 "チップ過熱"),
    5:  ("MOS过热/冷",        "MOS Over/Under Temp",           "MOS過温/低温"),
    6:  ("MOS温度异常",       "MOS Temp Anomaly",              "MOS温度異常"),
    7:  ("壳体过热/冷",       "Shell Over/Under Temp",         "筐体過温/低温"),
    8:  ("壳体温度异常",      "Shell Temp Anomaly",            "筐体温度異常"),
    9:  ("绕组过热",          "Winding Overheat",              "巻線過熱"),
    10: ("转子编码器1错误",   "Rotor Encoder 1 Error",         "ロータエンコーダ1エラー"),
    11: ("转子编码器2错误",   "Rotor Encoder 2 Error",         "ロータエンコーダ2エラー"),
    12: ("输出编码器错误",    "Output Encoder Error",          "出力エンコーダエラー"),
    13: ("储存数据错误",      "Storage Data Error",            "記憶データエラー"),
    14: ("异常复位",          "Abnormal Reset",                "異常リセット"),
    15: ("等待解锁",          "Waiting Unlock",                "アンロック待ち"),
    16: ("驱动验证错误",      "Drive Verify Error",            "ドライブ検証エラー"),
    17: ("标定模式",          "Calibration Mode",              "キャリブレーションモード"),
    18: ("通信校验错误",      "Communication CRC Error",       "通信CRCエラー"),
    19: ("驱动版本过低",      "Drive Version Too Low",         "ドライブバージョン低"),
    20: ("固件型号错误",      "Firmware Model Error",          "ファームウェアモデルエラー"),
    21: ("编码器角度异常",    "Encoder Angle Anomaly",         "エンコーダ角度異常"),
}

LANG_IDX = {"zh": 0, "en": 1, "ja": 2}


def decode_errors(merror: int, lang: str = "zh") -> list[str]:
    """将故障码解析为字符串列表"""
    if merror == 0:
        return []
    idx = LANG_IDX.get(lang, 0)
    result = []
    for bit, names in ERROR_BITS.items():
        if merror & (1 << bit):
            result.append(f"bit{bit}: {names[idx]}")
    if merror and not result:
        result.append(f"0x{merror:08X}")
    return result
