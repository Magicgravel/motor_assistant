# 舵机串口监听工具 - 完整解决方案

## 📌 概述

这是为舵机上位机系统实现的**完整串口通信监听工具**，可以在系统运行时实时捕获、解析、分析并记录舵机与控制器的所有通信数据。

## 🎯 解决的问题

在舵机上位机工作时，经常需要：
- ✅ 实时监听串口的通信数据
- ✅ 验证发送/接收的数据是否正确
- ✅ 检测通信中的错误（CRC、帧头、超时等）
- ✅ 分析舵机的工作状态和响应
- ✅ 记录完整的通信历史用于调试
- ✅ 生成性能报告和统计分析

**本工具完全解决了这些需求！**

## 📦 文件清单

| 文件 | 说明 | 位置 |
|-----|------|------|
| `serial_monitor.py` | 🔧 核心监听库，包含 `SerialMonitor` 类 | `motor_assistant/` |
| `monitor_serial.py` | 📟 命令行工具，开箱即用 | 项目根目录 |
| `demo_monitor.py` | 🎓 5 个交互式演示 | 项目根目录 |
| `MONITOR_QUICKSTART.md` | ⚡ 快速启动指南 | 项目根目录 |
| `serial_monitor_guide.md` | 📖 完整使用文档 | `docs/` |
| `SERIAL_MONITOR_README.md` | 📑 本文档 | 项目根目录 |

## 🚀 三步上手

### 步骤 1: 列出可用串口

```bash
python monitor_serial.py --list-ports
```

输出：
```
可用串口:
────────────────────────────────────────────
  /dev/ttyUSB0     | USB2.0-Serial
                    制造商: Silicon Labs
```

### 步骤 2: 启动监听

```bash
python monitor_serial.py -p /dev/ttyUSB0 -o communication.json
```

按 `Ctrl+C` 停止。

### 步骤 3: 查看结果

```bash
cat communication.json  # 查看 JSON 日志
```

## 💻 使用示例

### 示例 1: 命令行快速监听

```bash
# 监听 30 秒
python monitor_serial.py -p /dev/ttyUSB0 -t 30 -o log.json

# 导出为纯文本
python monitor_serial.py -p /dev/ttyUSB0 -f txt -o log.txt
```

### 示例 2: Python 代码集成

```python
from motor_assistant.serial_monitor import SerialMonitor
import time

# 创建监听器
monitor = SerialMonitor()

# 启动监听
monitor.start_monitoring(
    port="/dev/ttyUSB0",
    on_frame_captured=lambda f: print(f"✓ {f.direction} {f.frame_type} {f.hex_str[:40]}")
)

# 监听 10 秒（期间运行你的舵机程序）
time.sleep(10)

# 停止并导出
monitor.stop_monitoring()
stats = monitor.get_stats()

print(f"\n📊 统计:")
print(f"  总帧数: {stats.total_frames}")
print(f"  错误率: {stats.error_count / stats.total_frames * 100:.2f}%")
print(f"  CRC失败: {stats.crc_fail_count}")

# 保存日志
monitor.export_log("communication.json", format="json")
```

### 示例 3: 实时错误监控

```python
from motor_assistant.serial_monitor import SerialMonitor, SerialFrame

def on_frame(frame: SerialFrame):
    # 检测错误
    if not frame.is_valid:
        print(f"❌ 错误: {frame.error_msg}")
    
    # 检测 CRC 失败
    if not frame.crc_ok:
        print(f"⚠️  CRC 校验失败: {frame.hex_str}")
    
    # 解析舵机状态
    if frame.frame_type == "RSP" and frame.parsed_data:
        data = frame.parsed_data
        if data.get("error_details"):
            print(f"🚨 舵机报错: {data['error_details']}")
        temp = data.get("shell_temp_C", 0)
        if temp > 80:
            print(f"⚠️  温度警告: {temp}°C")

monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0", on_frame_captured=on_frame)
```

### 示例 4: 交互式演示

```bash
python demo_monitor.py
```

选择一个演示：
1. 基础监听
2. 帧数据分析
3. 导出日志
4. 错误检测
5. 性能监控

## 🎯 主要特性

### 1. 自动协议解析

```
原始数据: FE EE 01 00 00 00 00 00 00 00 00 00 00 00 00 00 C3 86 18 E2
解析字段:
  - 舵机 ID: 1
  - 工作模式: FOC 闭环
  - 期望扭矩: 0.1234 N·m
  - 期望速度: 1.5678 rad/s
  - 期望位置: 3.1416 rad
```

### 2. CRC32 验证

```
✓ CRC 校验通过  E218C386
❌ CRC 校验失败 E218C386 != FF1234AB
```

### 3. 实时统计

```
[60s] 帧:  1200 | 速率: 20.0 fps | 错误: 0.50% | CRC:   0
```

### 4. 灵活导出

```bash
# JSON 格式（便于程序处理）
monitor.export_log("log.json", format="json")

# 纯文本格式（便于人工查看）
monitor.export_log("log.txt", format="txt")
```

### 5. 智能 Echo 处理

自动检测和处理 1-Wire 单总线的 echo：

```python
# 1-Wire 单总线（需要跳过 echo）
monitor.start_monitoring("/dev/ttyUSB0", echo_mode=True)

# 普通半双工（无 echo）
monitor.start_monitoring("/dev/ttyUSB0", echo_mode=False)
```

## 📊 数据结构

### SerialFrame - 单条通信帧

主要字段：
```python
frame.timestamp      # 时间戳: "14:30:45.123"
frame.direction      # "TX" 或 "RX"
frame.data          # 原始字节数据
frame.hex_str       # 十六进制: "FE EE 01 00..."
frame.frame_type    # "CMD" / "RSP" / "UNKNOWN"
frame.motor_id      # 舵机 ID (0-14)
frame.mode          # 工作模式 (0=锁定, 1=FOC)
frame.is_valid      # 帧是否有效
frame.crc_ok        # CRC 校验是否通过
frame.parsed_data   # 解析的参数 {"motor_id": 1, "mode": "FOC", ...}
frame.error_msg     # 错误信息（如有）
```

### MonitorStats - 统计信息

```python
stats.total_frames      # 总帧数
stats.tx_count         # 发送帧数
stats.rx_count         # 接收帧数  
stats.valid_count      # 有效帧数
stats.error_count      # 错误帧数
stats.crc_fail_count   # CRC 失败数
stats.start_time       # 开始时间
stats.elapsed          # 已用时间（秒）
```

## 🔍 命令行参考

### 基本用法

```bash
python monitor_serial.py [选项]
```

### 主要选项

```
-p, --port PORT       串口号（必需）
-b, --baudrate RATE   波特率（默认 6000000）
-o, --output FILE     输出文件
-f, --format FORMAT   输出格式: json | txt（默认 json）
-t, --time SEC        监听时长（秒，不指定则一直监听）
--echo                启用 Echo 模式（默认）
--no-echo            禁用 Echo 模式
--list-ports         列出所有可用串口
-h, --help           显示帮助
```

### 常用命令

```bash
# 1. 列出所有串口
python monitor_serial.py --list-ports

# 2. 实时监听（Ctrl+C 停止）
python monitor_serial.py -p /dev/ttyUSB0

# 3. 监听 30 秒自动停止
python monitor_serial.py -p /dev/ttyUSB0 -t 30

# 4. 保存到 JSON 文件
python monitor_serial.py -p /dev/ttyUSB0 -o data.json

# 5. 保存为纯文本
python monitor_serial.py -p /dev/ttyUSB0 -f txt -o data.txt

# 6. 与其他工具结合
python monitor_serial.py -p /dev/ttyUSB0 | grep "错误"
```

## 📈 JSON 输出示例

```json
{
  "metadata": {
    "port": "/dev/ttyUSB0",
    "baudrate": 6000000,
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
      "timestamp": "14:30:45.124",
      "direction": "TX",
      "frame_type": "CMD",
      "motor_id": 1,
      "is_valid": true,
      "crc_ok": true,
      "hex_str": "FE EE 01 00 00 00 00 00 00 00 00 00 00 00 00 00 C3 86 18 E2",
      "parsed_data": {
        "motor_id": 1,
        "mode": "FOC",
        "torque_Nm": 0.0,
        "speed_rad/s": 0.0,
        "position_rad": 0.0
      }
    }
  ]
}
```

## 🛠️ API 速查

### 创建监听器

```python
from motor_assistant.serial_monitor import SerialMonitor

monitor = SerialMonitor(
    max_frames=1000,    # 最多保存多少条帧（默认 1000）
    echo_mode=True      # 1-Wire 单总线模式（默认 True）
)
```

### 启动监听

```python
monitor.start_monitoring(
    port="/dev/ttyUSB0",            # 串口号（必需）
    baudrate=6_000_000,             # 波特率
    echo_mode=True,                 # Echo 模式
    on_frame_captured=callback_fn,  # 帧到达回调
    on_error=error_callback         # 错误回调
)
```

### 数据访问

```python
frames = monitor.get_frames()           # 获取所有帧
frames = monitor.get_frames(count=10)   # 获取最近 10 条
stats = monitor.get_stats()             # 获取统计信息
monitor.clear_frames()                  # 清空记录
```

### 导出日志

```python
monitor.export_log("log.json", format="json")  # JSON 格式
monitor.export_log("log.txt", format="txt")    # 纯文本
```

### 停止监听

```python
monitor.stop_monitoring(timeout=2.0)
is_listening = monitor.is_monitoring()
```

## 🔗 集成示例

### 与主程序集成

```python
# main.py
from motor_assistant.serial_worker import SerialWorker
from motor_assistant.serial_monitor import SerialMonitor
from PyQt5.QtWidgets import QApplication

# 创建 UI
app = QApplication([])

# 创建控制工作线程
controller = SerialWorker()

# 创建监听工具
monitor = SerialMonitor()

# 启动监听
monitor.start_monitoring("/dev/ttyUSB0")

# 启动 UI
controller.open_port("/dev/ttyUSB0")
# ... 运行 UI ...

# 清理
monitor.export_log("debug.json")
monitor.stop_monitoring()
controller.close_port()
```

### PyQt5 窗口集成

```python
from PyQt5.QtCore import pyqtSlot, QThread
from motor_assistant.serial_monitor import SerialMonitor

class MonitorWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.monitor = SerialMonitor()
    
    @pyqtSlot()
    def on_connect(self):
        port = self.port_combo.currentText()
        self.monitor.start_monitoring(
            port,
            on_frame_captured=self.update_log
        )
        self.status_bar.showMessage(f"监听中: {port}")
    
    def update_log(self, frame):
        self.log_text.append(f"[{frame.timestamp}] {frame.hex_str}")
    
    @pyqtSlot()
    def on_disconnect(self):
        self.monitor.stop_monitoring()
        self.monitor.export_log("communication.json")
        self.status_bar.showMessage("已停止")
```

## 📚 文档

- **[快速启动指南](MONITOR_QUICKSTART.md)** - 5 分钟上手
- **[完整使用指南](docs/serial_monitor_guide.md)** - 详细 API 和高级用法
- **[舵机协议文档](docs/舵机协议.md)** - 硬件协议规格
- **[项目 README](README.md)** - 整体项目介绍

## ⚡ 快速问题解答

**Q: 如何列出可用串口？**
```bash
python monitor_serial.py --list-ports
```

**Q: 命令行实时显示日志的同时保存到文件？**
```bash
python monitor_serial.py -p /dev/ttyUSB0 -o log.json -t 60
```

**Q: 如何在 Python 中使用？**
```python
from motor_assistant.serial_monitor import SerialMonitor
monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0")
```

**Q: 支持哪些输出格式？**
答：支持 `json` 和 `txt` 两种格式。

**Q: 如何处理 CRC 失败？**
答：在 `on_frame` 回调中检查 `frame.crc_ok` 字段。

**Q: 是否会阻塞主程序？**
答：否，监听在独立线程中运行。

## 🐛 故障排除

### 1. "无法打开串口"

```bash
# 检查端口是否存在
python monitor_serial.py --list-ports

# Linux 权限问题
sudo usermod -a -G dialout $USER
# 然后重新登录
```

### 2. "CRC 校验失败"

- 检查硬件连接
- 更换串口线
- 检查是否有电磁干扰

### 3. "未收到任何数据"

- 检查舵机是否通电
- 确保上位机程序正在发送命令
- 验证串口参数是否正确

## 📞 支持和反馈

- 查看 [完整文档](docs/serial_monitor_guide.md)
- 参考 [舵机协议](docs/舵机协议.md)
- 运行 [演示脚本](demo_monitor.py)

## ✨ 工具亮点

✅ **零配置**  - 开箱即用，无需复杂配置  
✅ **自动解析** - 根据协议自动解析数据包  
✅ **完整验证** - CRC、帧头、长度自动检查  
✅ **灵活导出** - JSON 和纯文本双格式  
✅ **易于集成** - 清晰的 API 和丰富的回调  
✅ **实时监控** - 支持实时性能监测  
✅ **错误检测** - 自动识别和报告通信错误  
✅ **多模式支持** - 支持 Echo 和非 Echo 两种模式  

---

**准备好了？** 👉 运行 `python monitor_serial.py --help` 开始！
