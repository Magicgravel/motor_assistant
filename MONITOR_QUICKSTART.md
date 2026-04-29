# 串口监听工具 - 快速启动指南

## 📋 工具概览

我们为舵机上位机系统实现了一套完整的**串口通信监听工具**，可以在系统运行时实时监听、捕获、解析和记录所有的舵机通信数据。

## 🎯 核心功能

| 功能 | 说明 |
|-----|------|
| 🔍 实时监听 | 自动捕获串口的所有 TX/RX 数据 |
| 📊 协议解析 | 根据 J288/S288 协议自动解析数据包 |
| ✅ CRC 验证 | 自动检查每个数据包的完整性 |
| 📈 数据分析 | 统计帧数、错误率、性能指标 |
| 💾 灵活导出 | 支持 JSON 和纯文本格式 |
| 🧵 非阻塞 | 独立线程，不影响主程序 |

## 📦 包含的文件

```
motor_assistant/
├── serial_monitor.py          ✨ 核心监听工具类 (SerialMonitor)
documents/
├── serial_monitor_guide.md     📖 详细使用指南

根目录/
├── monitor_serial.py           🔧 命令行工具
└── demo_monitor.py            🎓 交互式演示脚本
```

## 🚀 三种使用方式

### 方式 1: 命令行工具（推荐新手）

```bash
# 基础使用
python monitor_serial.py -p /dev/ttyUSB0

# 监听并保存日志
python monitor_serial.py -p /dev/ttyUSB0 -o communication.json -t 30

# 列出所有可用串口
python monitor_serial.py --list-ports

# 显示帮助
python monitor_serial.py --help
```

### 方式 2: Python 脚本集成

```python
from motor_assistant.serial_monitor import SerialMonitor

# 创建并启动监听
monitor = SerialMonitor()
monitor.start_monitoring(
    port="/dev/ttyUSB0",
    baudrate=6000000,
    on_frame_captured=lambda f: print(f"收到帧: {f.hex_str}")
)

# 监听任意时长
import time
time.sleep(10)

# 停止并导出
monitor.stop_monitoring()
stats = monitor.get_stats()
print(f"捕获到 {stats.total_frames} 条帧")
monitor.export_log("communication.json")
```

### 方式 3: 交互式演示

```bash
python demo_monitor.py
```

然后选择一个演示方案：
- 基础监听
- 帧数据分析  
- 导出日志
- 错误检测
- 性能监控

## 💡 常见使用场景

### 场景 1: 调试通信

在开发舵机控制程序时，实时监听所有通信：

```bash
# 终端 1: 启动监听
python monitor_serial.py -p /dev/ttyUSB0

# 终端 2: 运行你的舵机程序
python main.py
```

### 场景 2: 长期运行记录

在生产环境中记录完整的通信日志：

```bash
# 后台运行，持续监听
nohup python monitor_serial.py \
    -p /dev/ttyUSB0 \
    -o logs/communication_$(date +%Y%m%d_%H%M%S).json \
    -t 3600 &
```

### 场景 3: 性能测试

分析通信性能和错误率：

```python
from motor_assistant.serial_monitor import SerialMonitor
import time

monitor = SerialMonitor()
monitor.start_monitoring("/dev/ttyUSB0")

time.sleep(60)  # 监听 1 分钟

monitor.stop_monitoring()
stats = monitor.get_stats()

print(f"总帧数: {stats.total_frames}")
print(f"错误率: {stats.error_count / stats.total_frames * 100:.2f}%")
print(f"CRC失败: {stats.crc_fail_count}")
```

### 场景 4: 实时监控面板

创建一个实时显示通信状态的监控面板：

```python
from motor_assistant.serial_monitor import SerialMonitor
import time

class RealtimeMonitor:
    def __init__(self):
        self.monitor = SerialMonitor()
        self.stats = {}
    
    def on_frame(self, frame):
        # 更新实时UI或数据库
        pass
    
    def run(self):
        self.monitor.start_monitoring(
            "/dev/ttyUSB0",
            on_frame_captured=self.on_frame
        )
        
        while True:
            stats = self.monitor.get_stats()
            # 更新显示面板
            time.sleep(1)

# 运行
monitor = RealtimeMonitor()
monitor.run()
```

## 📊 API 快速参考

### SerialMonitor 主类

```python
# 初始化
monitor = SerialMonitor(
    max_frames=1000,    # 最多保存多少条帧
    echo_mode=True      # 1-Wire 单总线模式
)

# 启动监听
monitor.start_monitoring(
    port="/dev/ttyUSB0",
    baudrate=6_000_000,
    echo_mode=True,
    on_frame_captured=callback_func,  # 可选回调
    on_error=error_callback             # 可选错误回调
)

# 停止监听
monitor.stop_monitoring(timeout=2.0)

# 数据访问
frames = monitor.get_frames(count=10)    # 获取最近 10 条帧
stats = monitor.get_stats()              # 获取统计信息
monitor.clear_frames()                   # 清空记录

# 导出
monitor.export_log("log.json", format="json")  # JSON 格式
monitor.export_log("log.txt", format="txt")    # 纯文本
```

### SerialFrame 帧对象

主要字段：
- `timestamp`: 时间戳 (HH:MM:SS.mmm)
- `direction`: "TX" 或 "RX"
- `frame_type`: "CMD" (命令) | "RSP" (响应)
- `motor_id`: 舵机 ID (0-14)
- `mode`: 工作模式 (0=锁定, 1=FOC)
- `is_valid`: 帧是否有效
- `crc_ok`: CRC 校验是否通过
- `parsed_data`: 解析的参数字典
- `hex_str`: 十六进制表示

### MonitorStats 统计对象

- `total_frames`: 总帧数
- `tx_count`: 发送帧数
- `rx_count`: 接收帧数
- `valid_count`: 有效帧数
- `error_count`: 错误帧数
- `crc_fail_count`: CRC 失败数
- `start_time`: 开始时间
- `elapsed`: 已用时间(秒)

## 🔧 命令行工具详细用法

### 格式

```bash
python monitor_serial.py [选项]
```

### 常用选项

| 选项 | 说明 | 示例 |
|-----|------|------|
| `-p, --port PORT` | 串口号（必需） | `-p /dev/ttyUSB0` |
| `-b, --baudrate RATE` | 波特率 | `-b 6000000` |
| `-o, --output FILE` | 输出文件 | `-o log.json` |
| `-f, --format FMT` | 输出格式 | `-f json` / `-f txt` |
| `-t, --time SEC` | 监听时长（秒） | `-t 30` |
| `-e, --echo` | 启用 echo 模式（默认） | |
| `--no-echo` | 禁用 echo 模式 | |
| `--list-ports` | 列出可用串口 | |
| `-h, --help` | 显示帮助 | |

### 使用示例

```bash
# 1. 列出所有可用串口
python monitor_serial.py --list-ports

# 2. 实时监听（Ctrl+C 停止）
python monitor_serial.py -p /dev/ttyUSB0

# 3. 监听 30 秒后自动停止
python monitor_serial.py -p /dev/ttyUSB0 -t 30

# 4. 监听并保存到 JSON 文件
python monitor_serial.py -p /dev/ttyUSB0 -o communication.json

# 5. 导出为纯文本
python monitor_serial.py -p /dev/ttyUSB0 -f txt -o log.txt

# 6. 使用不同波特率（非标准情况）
python monitor_serial.py -p /dev/ttyUSB0 -b 115200

# 7. 禁用 echo 模式
python monitor_serial.py -p /dev/ttyUSB0 --no-echo
```

## 📋 日志文件格式说明

### JSON 格式结构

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
      "error_count": 2,
      "crc_fail_count": 0
    }
  },
  "frames": [
    {
      "timestamp": "14:30:45.123",
      "direction": "TX",
      "frame_type": "CMD",
      "motor_id": 1,
      "hex_str": "FE EE 01 00 ...",
      "is_valid": true,
      "crc_ok": true,
      "parsed_data": {
        "motor_id": 1,
        "mode": "FOC",
        "torque_Nm": 0.1234,
        "speed_rad/s": 1.5678,
        "position_rad": 3.1416
      }
    }
  ]
}
```

### 纯文本格式

包含人类可读的统计信息和逐帧记录。

## ⚙️ 故障排除

### 问题: "无法打开串口"

```bash
# 1. 检查端口是否存在
python monitor_serial.py --list-ports

# 2. 检查权限（Linux/Mac）
sudo usermod -a -G dialout $USER

# 3. 重新登录后再试
```

### 问题: "CRC 校验失败"

**原因:** 通信线路有干扰或舵机固件问题

**处理:**
- 检查硬件连接
- 尝试更换串口线
- 检查是否有电磁干扰

### 问题: "未收到任何数据"

**排查:**
1. 舵机是否通电？
2. 上位机是否发送了命令？
3. 显示板或控制程序是否正在运行？

## 📚 详细文档

- [完整使用指南](docs/serial_monitor_guide.md) - 高级用法和 API 参考
- [舵机协议文档](docs/舵机协议.md) - 协议详细规格
- [项目 README](README.md) - 项目整体介绍

## 🎓 学习路径

1. **新手入门**
   - 运行命令行工具: `python monitor_serial.py -p /dev/ttyUSB0`
   - 查看帮助: `python monitor_serial.py --help`

2. **学习脚本集成**
   - 运行演示: `python demo_monitor.py`
   - 阅读 [完整使用指南](docs/serial_monitor_guide.md)

3. **实际应用**
   - 在自己的项目中集成 SerialMonitor
   - 自定义帧处理逻辑
   - 构建监控系统

## ✨ 特色功能

### 1. 智能 Echo 处理

自动检测和处理 1-Wire 单总线的 echo，支持两种模式：

```python
# 1-Wire 单总线（需要跳过 echo）
monitor.start_monitoring("/dev/ttyUSB0", echo_mode=True)

# 普通半双工（无 echo）
monitor.start_monitoring("/dev/ttyUSB0", echo_mode=False)
```

### 2. 详细的错误报告

```
❌ 错误: 帧头错误 (期望 FC EE, 实际 FE EE)
⚠️ CRC 校验失败
🚨 舵机报错: bit4: 芯片过热, bit9: 绕组过热
```

### 3. 实时性能监控

```
[60s] 帧:  1200 | 速率: 20.0 fps | 错误: 0.50% | CRC:   0
```

### 4. 完整的统计分析

```
总帧数: 10000
发送: 5000, 接收: 5000
有效: 9950, 错误: 50
CRC失败: 2
```

## 🤝 工具集成

### 与主程序集成

```python
from motor_assistant.serial_worker import SerialWorker
from motor_assistant.serial_monitor import SerialMonitor

# 同时运行控制和监听
controller = SerialWorker()
monitor = SerialMonitor()

monitor.start_monitoring("/dev/ttyUSB0")
controller.open_port("/dev/ttyUSB0")

# ... 控制舵机 ...

monitor.stop_monitoring()
monitor.export_log("debug.json")
```

### 与 PyQt GUI 集成

```python
from PyQt5.QtCore import pyqtSlot
from motor_assistant.serial_monitor import SerialMonitor

class MainWindow(QMainWindow):
    def __init__(self):
        self.monitor = SerialMonitor()
    
    @pyqtSlot()
    def start_monitor(self):
        self.monitor.start_monitoring(
            self.port_combo.currentText(),
            on_frame_captured=self.update_ui
        )
    
    def update_ui(self, frame):
        # 更新 UI 显示
        self.log_display.append(str(frame))
```

## 📞 技术支持

若有问题或建议，请参考：
- [使用指南](docs/serial_monitor_guide.md)
- 项目 GitHub Issues
- 舵机协议文档

---

👉 **下一步：** 运行 `python monitor_serial.py --help` 或 `python demo_monitor.py` 开始使用！
