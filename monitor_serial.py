#!/usr/bin/env python3
"""
串口监听工具 - 命令行界面
用于实时监听舵机与上位机的通信数据
"""
import sys
import time
import argparse
from pathlib import Path

from motor_assistant.serial_monitor import SerialMonitor, SerialFrame
from motor_assistant.serial_worker import list_port_infos


def print_frame(frame: SerialFrame):
    """打印单条帧"""
    print(f"[{frame.timestamp}] {frame.direction:2} | {frame.frame_type:7} "
          f"ID={frame.motor_id:2} | {frame.length:2}B | {frame.hex_str[:50]}", end="")
    
    if not frame.is_valid:
        print(f" | ❌ {frame.error_msg}")
    elif not frame.crc_ok:
        print(f" | ⚠️  CRC 校验失败")
    else:
        print(f" | ✓")
    
    # 如果有解析数据，打印关键字段
    if frame.parsed_data:
        if frame.frame_type == "CMD":
            data = frame.parsed_data
            print(f"    └─ {data['mode']} | 扭矩={data['torque_Nm']:.4f}Nm "
                  f"| 速度={data['speed_rad/s']:.4f}rad/s | 位置={data['position_rad']:.4f}rad")
        elif frame.frame_type == "RSP":
            data = frame.parsed_data
            print(f"    └─ 温度={data['shell_temp_C']}°C | 电压={data['voltage_V']:.1f}V | "
                  f"扭矩={data['torque_Nm']:.4f}Nm | 速度={data['speed_rad/s']:.4f}rad/s")
            if data.get('error_details'):
                print(f"    └─ 错误: {', '.join(data['error_details'])}")


def print_stats(monitor: SerialMonitor):
    """打印统计信息"""
    stats = monitor.get_stats()
    print("\n" + "=" * 70)
    print("监听统计")
    print("=" * 70)
    print(f"开始时间: {stats.start_time}")
    print(f"总帧数: {stats.total_frames:6} | TX: {stats.tx_count:6} | RX: {stats.rx_count:6}")
    print(f"有效帧: {stats.valid_count:6} | 错误帧: {stats.error_count:6}")
    print(f"CRC失败: {stats.crc_fail_count:6}")
    print("=" * 70 + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="串口通信监听工具 - 实时捕获舵机通信数据",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 监听 /dev/ttyUSB0 并保存到 log.json
  python monitor_serial.py -p /dev/ttyUSB0 -o log.json
  
  # 列出所有可用串口
  python monitor_serial.py --list-ports
  
  # 监听30秒后自动保存
  python monitor_serial.py -p /dev/ttyUSB0 -o log.json -t 30
        """
    )
    
    parser.add_argument(
        "-p", "--port",
        help="串口号 (e.g. /dev/ttyUSB0 或 COM3)"
    )
    parser.add_argument(
        "-b", "--baudrate",
        type=int,
        default=6000000,
        help="波特率 (默认: 6000000)"
    )
    parser.add_argument(
        "-o", "--output",
        help="输出日志文件路径 (默认: monitor_YYYY-MM-DD_HH-MM-SS.json)"
    )
    parser.add_argument(
        "-f", "--format",
        choices=["json", "txt"],
        default="json",
        help="输出格式 (默认: json)"
    )
    parser.add_argument(
        "-t", "--time",
        type=float,
        help="监听时长（秒）"
    )
    parser.add_argument(
        "-e", "--echo",
        action="store_true",
        default=True,
        help="启用 echo 模式（1-Wire 单总线，默认启用）"
    )
    parser.add_argument(
        "--no-echo",
        dest="echo",
        action="store_false",
        help="禁用 echo 模式"
    )
    parser.add_argument(
        "--list-ports",
        action="store_true",
        help="列出所有可用串口"
    )
    
    args = parser.parse_args()
    
    # 列出端口
    if args.list_ports:
        print("可用串口:")
        print("-" * 70)
        ports = list_port_infos()
        if not ports:
            print("  未检测到串口")
        else:
            for p in ports:
                print(f"  {p['device']:12} | {p['description']}")
                if p.get('manufacturer'):
                    print(f"                  制造商: {p['manufacturer']}")
                if p.get('serial_number'):
                    print(f"                  序列号: {p['serial_number']}")
        print("-" * 70)
        return 0
    
    # 需要指定端口
    if not args.port:
        print("❌ 错误: 需要指定串口号 (-p/--port)")
        print("   使用 --list-ports 列出所有可用串口")
        return 1
    
    # 生成输出文件名
    if not args.output:
        now = time.strftime("%Y-%m-%d_%H-%M-%S")
        args.output = f"communication_{now}.{args.format}"
    
    # 启动监听
    monitor = SerialMonitor(max_frames=5000, echo_mode=args.echo)
    
    print("=" * 70)
    print("🚀 启动串口监听工具")
    print("=" * 70)
    print(f"📡 端口: {args.port}")
    print(f"🔧 波特率: {args.baudrate:,} bps")
    print(f"🔁 Echo 模式: {'启用' if args.echo else '禁用'}")
    print(f"💾 输出文件: {args.output}")
    if args.time:
        print(f"⏱️  监听时长: {args.time} 秒")
    print("=" * 70)
    print("等待数据... (按 Ctrl+C 停止)")
    print("-" * 70 + "\n")
    
    def on_frame(frame: SerialFrame):
        print_frame(frame)
    
    def on_error(msg: str):
        print(f"❌ 错误: {msg}")
    
    if not monitor.start_monitoring(
        port=args.port,
        baudrate=args.baudrate,
        echo_mode=args.echo,
        on_frame_captured=on_frame,
        on_error=on_error,
    ):
        print("❌ 无法启动监听，请检查端口是否存在且可访问")
        return 1
    
    try:
        if args.time:
            # 监听指定时长
            time.sleep(args.time)
        else:
            # 监听直到 Ctrl+C
            while monitor.is_monitoring():
                time.sleep(0.1)
    
    except KeyboardInterrupt:
        print("\n\n⏹️  收到停止信号...")
    
    finally:
        # 停止监听
        print("正在停止监听...", end="", flush=True)
        monitor.stop_monitoring()
        print(" ✓\n")
        
        # 打印统计
        print_stats(monitor)
        
        # 导出日志
        print(f"💾 导出日志到: {args.output}...", end="", flush=True)
        if monitor.export_log(args.output, format=args.format):
            print(" ✓\n")
            print(f"✅ 成功! 共记录 {monitor.get_stats().total_frames} 条帧")
            return 0
        else:
            print(" ❌\n")
            return 1


if __name__ == "__main__":
    sys.exit(main())
