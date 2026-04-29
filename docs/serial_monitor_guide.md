# 串口监听工具 - 使用指南

## 概述

`serial_monitor.py` 是一个强大的串口通信监听工具，专为舵机上位机系统设计。在上位机工作时，它可以实时监听、捕获、解析和记录与舵机的所有通信数据。

## 功能特性

- 🔍 **实时监听**: 自动捕获串口的所有发送/接收数据
- 📊 **自动解析**: 根据 J288/S288 协议自动解析每个数据包
- ✅ **CRC 验证**: 自动检查每个数据包的 CRC32 校验值
- 📝 **灵活导出**: 支持 JSON 和纯文本两种日志格式
- 📈 **统计分析**: 提供详细的通信统计信息
- 🧵 **多线程**: 独立线程运行，不阻塞主程序
- 🔄 **双模式**: 支持 Echo 模式（1-Wire 单总线）和常规模式

## 安装

该工具已内置在项目中，无需额外安装。确保已安装依赖：

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 命令行使用 - 监听串口

```bash
# 基础使用：监听 /dev/ttyUSB0
python monitor_serial.py -p /dev/ttyUSB0

# 指定输出文件（JSON 格式）
python monitor_serial.py -p /dev/ttyUSB0 -o communication.json

# 监听 30 秒后自动停止并保存
python monitor_serial.py -p /dev/ttyUSB0 -t 30 -o log.json

# 导出为纯文本格式
python monitor_serial.py -p /dev/ttyUSB0 -f txt -o communication.txt

# 禁用 Echo 模式（某些半双工串口）
python monitor_serial.py -p /dev/ttyUSB0 --no-echo
```

### 2. 列出可用串口

```bash
# 列出所有可用串口及其信息
python monitor_serial.py --list-ports

# 输出示例：
# 可用串口:
# ──────────────────────────────────────────
#   /dev/ttyUSB0     | USB2.0-Serial
#                     制造商: Silicon Labs
#                     序列号: 01234567890ABCD
# ──────────────────────────────────────────
```

### 3. 在 Python 代码中使用

```python
from motor_assistant.serial_monitor import SerialMonitor, SerialFrame

# 创建监听器
monitor = SerialMonitor(max_frames=10000, echo_mode=True)

# 定义回调函数
def on_frame(frame: SerialFrame):
    """处理每接收到的数据包"""
    print(f"[{frame.timestamp}] {frame.direction} | {frame.hex_str}")
    if frame.parsed_data:
        print(f"  解析数据: {frame.parsed_data}")

def on_error(msg: str):
    """处理错误"""
    print(f"错误: {msg}")

# 启动监听
monitor.start_monitoring(
    port="/dev/ttyUSB0",
    baudrate=6000000,
    echo_mode=True,
    on_frame_captured=on_frame,
    on_error=on_error,
)

# 监听 10 秒
import time
time.sleep(10)

# 停止监听
monitor.stop_monitoring()

# 获取统计信息
stats = monitor.get_stats()
print(f"总帧数: {stats.total_frames}")
print(f"发送: {stats.tx_count}, 接收: {stats.rx_count}")
print(f"CRC失败: {stats.crc_fail_count}")

# 导出日志
monitor.export_log("communication.json", format="json")
```

## API 参考

### SerialMonitor 类

主要的监听类。

#### 初始化

```python
SerialMonitor(max_frames: int = 1000, echo_mode: bool = True)
```

**参数:**
- `max_frames`: 最多保存多少条帧记录（超过此数量时，最旧的帧会被删除）
- `echo_mode`: 是否启用 echo 模式（1-Wire 单总线情况下为 True）

#### 启动/停止

```python
start_monitoring(
    port: str,
    baudrate: int = 6000000,
    echo_mode: bool = True,
    on_frame_captured: Optional[Callable] = None,
    on_error: Optional[Callable] = None,
) -> bool

stop_monitoring(timeout: float = 2.0) -> bool

is_monitoring() -> bool
```

#### 数据访问

```python
get_frames(count: Optional[int] = None) -> list[SerialFrame]  # 获取最近的帧
get_stats() -> MonitorStats  # 获取统计信息
clear_frames()  # 清空记录
```

#### 数据导出

```python
export_log(filepath: str, format: str = "json") -> bool
```

**参数:**
- `filepath`: 输出文件路径
- `format`: "json" 或 "txt"

### SerialFrame 数据类

表示一条通信帧的数据结构。

**主要字段:**
- `timestamp`: str - 时间戳 (HH:MM:SS.mmm)
- `direction`: str - "TX" (发送) 或 "RX" (接收)
- `data`: bytes - 原始数据
- `length`: int - 数据长度
- `hex_str`: str - 十六进制显示
- `is_valid`: bool - 帧是否有效
- `frame_type`: str - "CMD" (命令) | "RSP" (响应) | "UNKNOWN"
- `motor_id`: int - 舵机 ID
- `mode`: int - 舵机工作模式 (0=锁定, 1=FOC)
- `crc_ok`: bool - CRC 校验是否通过
- `error_msg`: str - 错误信息（如有）
- `parsed_data`: dict - 解析的字段数据

### MonitorStats 数据类

监听统计信息。

**字段:**
- `total_frames`: int - 总帧数
- `tx_count`: int - 发送帧数
- `rx_count`: int - 接收帧数
- `valid_count`: int - 有效帧数
- `error_count`: int - 错误帧数
- `crc_fail_count`: int - CRC 失败数
- `start_time`: str - 开始时间
- `elapsed`: float - 已用时间（秒）

## 常见使用场景

### 场景 1: 调试舵机通信

在开发或调试舵机控制程序时，使用监听工具记录所有通信：

```python
# 启动监听并实时显示
monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0", on_frame_captured=print)

# 此时运行你的舵机控制程序
import subprocess
subprocess.run(["python", "main.py"])

# 停止监听并保存日志
monitor.stop_monitoring()
monitor.export_log("debug.json")
```

### 场景 2: 记录运行日志

在生产环境中记录舵机的工作状态：

```bash
# 运行 24 小时监听并生成日志
nohup python monitor_serial.py \
    -p /dev/ttyUSB0 \
    -o logs/servo_$(date +%Y%m%d).json \
    &
```

### 场景 3: 性能分析

分析通信性能和错误率：

```python
monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0")

# 运行测试...
import time
time.sleep(60)

monitor.stop_monitoring()
stats = monitor.get_stats()

# 计算错误率
error_rate = stats.error_count / stats.total_frames * 100
crc_fail_rate = stats.crc_fail_count / stats.total_frames * 100

print(f"总帧数: {stats.total_frames}")
print(f"错误率: {error_rate:.2f}%")
print(f"CRC失败率: {crc_fail_rate:.2f}%")
```

### 场景 4: 实时监控

创建一个监听面板，实时显示通信数据：

```python
from motor_assistant.serial_monitor import SerialMonitor, SerialFrame

class Monitor:
    def __init__(self):
        self.monitor = SerialMonitor()
        self.frame_count = 0
    
    def on_frame(self, frame: SerialFrame):
        self.frame_count += 1
        # 在这里更新 UI
        print(f"\r帧 #{self.frame_count}: {frame.hex_str[:30]}", end="")
    
    def run(self):
        self.monitor.start_monitoring(
            "/dev/ttyUSB0",
            on_frame_captured=self.on_frame
        )

# 使用
monitor = Monitor()
monitor.run()
```

## 日志文件格式

### JSON 格式

```json
{
  "metadata": {
    "port": "/dev/ttyUSB0",
    "baudrate": 6000000,
    "echo_mode": true,
    "start_time": "14:30:45.123",
    "stats": {
      "total_frames": 100,
      "tx_count": 50,
      "rx_count": 50,
      "valid_count": 98,
      "error_count": 2,
      "crc_fail_count": 0,
      "elapsed": 10.5
    }
  },
  "frames": [
    {
      "timestamp": "14:30:45.123",
      "direction": "TX",
      "data": "fee e01...",
      "length": 20,
      "hex_str": "FE EE 01 00 00 00 ...",
      "is_valid": true,
      "frame_type": "CMD",
      "motor_id": 1,
      "mode": 1,
      "crc_ok": true,
      "error_msg": "",
      "parsed_data": {
        "motor_id": 1,
        "mode": "FOC",
        "torque_Nm": 0.1234,
        "speed_rad/s": 1.5678,
        ...
      }
    },
    ...
  ]
}
```

### TXT 格式

纯文本日志包含统计信息和逐帧记录，便于人工查看。

## 故障排除

### 问题: "串口不存在"

**解决方案:**
```bash
# 列出所有可用串口
python monitor_serial.py --list-ports

# 确保用户有权限访问串口
sudo usermod -a -G dialout $USER
# 然后重新登录
```

### 问题: "CRC 校验失败"

**原因:** 串口通信中的数据损坏

**排查步骤:**
1. 检查硬件连接是否良好
2. 尝试降低波特率（虽然通常为 6000000）
3. 检查串口线是否质量良好
4. 查看是否有电磁干扰

### 问题: "无法读取数据"

**可能原因:**
1. 舵机未供电
2. 串口协议设置不正确（应为 8N1，6000000 bps）
3. 上位机未发送命令（舵机只在收到命令后才返回）

**解决方案:**
```python
# 验证舵机是否在线
monitor = SerialMonitor()
if monitor.start_monitoring("/dev/ttyUSB0"):
    time.sleep(2)
    frames = monitor.get_frames()
    if not frames:
        print("未收到数据 - 请检查:")
        print("1. 舵机是否通电")
        print("2. 上位机是否发送了命令")
        print("3. 串口参数是否正确")
```

## 高级用法

### 自定义帧处理

```python
def process_frame(frame: SerialFrame):
    """自定义帧处理逻辑"""
    # 只处理有效的响应帧
    if frame.frame_type == "RSP" and frame.is_valid:
        data = frame.parsed_data
        # 监测温度告警
        if data['shell_temp_C'] > 80:
            print(f"⚠️ 警告: 舵机 {frame.motor_id} 温度过高!")
        # 监测错误
        if data.get('error_details'):
            print(f"❌ 舵机 {frame.motor_id} 报错: {data['error_details']}")

monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0", on_frame_captured=process_frame)
```

### 实时统计

```python
import time

monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0")

# 每 5 秒打印一次统计
for i in range(60):
    time.sleep(5)
    stats = monitor.get_stats()
    print(f"[{i*5}s] 总帧: {stats.total_frames}, "
          f"错误: {stats.error_count}, "
          f"CRC失败: {stats.crc_fail_count}")

monitor.stop_monitoring()
```

## 许可证

该工具是 motor_assistant 项目的一部分。

## 相关文档

- [舵机协议文档](舵机协议.md)
- [项目 README](../README.md)
