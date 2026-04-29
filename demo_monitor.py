#!/usr/bin/env python3
"""
串口监听工具 - 测试和演示脚本
演示如何在代码中使用 SerialMonitor
"""
import time
import sys
from motor_assistant.serial_monitor import SerialMonitor, SerialFrame


def demo_basic_monitoring():
    """演示 1: 基础监听"""
    print("\n" + "="*70)
    print("演示 1: 基础监听")
    print("="*70)
    print("""
这个演示展示最基础的监听用法：
- 创建监听器
- 启动监听
- 接收回调通知
- 停止监听
    """)
    
    monitor = SerialMonitor()
    
    # 设置回调
    def on_frame(frame: SerialFrame):
        print(f"收到: {frame}")
    
    def on_error(msg: str):
        print(f"错误: {msg}")
    
    # 向用户询问串口
    port = input("请输入串口号 (例如 /dev/ttyUSB0): ").strip()
    if not port:
        print("跳过此演示")
        return
    
    print(f"启动监听 {port}...")
    if not monitor.start_monitoring(port, on_frame_captured=on_frame, on_error=on_error):
        print("无法打开串口")
        return
    
    print("监听 10 秒... (请运行舵机控制程序以生成通信数据)")
    try:
        time.sleep(10)
    except KeyboardInterrupt:
        pass
    
    monitor.stop_monitoring()
    
    # 显示统计
    stats = monitor.get_stats()
    print(f"\n📊 统计: 总帧 {stats.total_frames}, TX {stats.tx_count}, RX {stats.rx_count}")


def demo_frame_analysis():
    """演示 2: 帧数据分析"""
    print("\n" + "="*70)
    print("演示 2: 帧数据分析和统计")
    print("="*70)
    print("""
这个演示展示如何：
- 获取已记录的帧
- 分析帧的详细信息
- 统计通信性能
    """)
    
    monitor = SerialMonitor(max_frames=100)
    
    port = input("请输入串口号 (例如 /dev/ttyUSB0): ").strip()
    if not port:
        print("跳过此演示")
        return
    
    print(f"启动监听 {port}..., 按 Ctrl+C 停止")
    monitor.start_monitoring(port)
    
    try:
        time.sleep(10)
    except KeyboardInterrupt:
        pass
    
    monitor.stop_monitoring()
    
    # 分析帧
    print("\n📋 前 5 条帧的详细信息:")
    print("-" * 70)
    
    frames = monitor.get_frames(count=5)
    for i, frame in enumerate(frames, 1):
        print(f"\n帧 #{i}")
        print(f"  时间: {frame.timestamp}")
        print(f"  方向: {frame.direction} ({frame.frame_type})")
        print(f"  长度: {frame.length} 字节")
        print(f"  数据: {frame.hex_str[:60]}...")
        print(f"  有效: {'✓' if frame.is_valid else '✗'}")
        print(f"  CRC:  {'✓' if frame.crc_ok else '✗'}")
        
        if frame.parsed_data:
            print("  解析数据:")
            for key, val in frame.parsed_data.items():
                if isinstance(val, list):
                    print(f"    - {key}: {val}")
                else:
                    print(f"    - {key}: {val}")
    
    # 统计分析
    print("\n\n📊 通信统计:")
    print("-" * 70)
    stats = monitor.get_stats()
    frame_count = stats.total_frames
    if frame_count > 0:
        error_rate = (stats.error_count / frame_count) * 100
        crc_fail_rate = (stats.crc_fail_count / frame_count) * 100
        print(f"总帧数: {frame_count}")
        print(f"  发送: {stats.tx_count}")
        print(f"  接收: {stats.rx_count}")
        print(f"有效帧: {stats.valid_count} ({100-error_rate:.1f}%)")
        print(f"错误帧: {stats.error_count} ({error_rate:.1f}%)")
        print(f"CRC失败: {stats.crc_fail_count} ({crc_fail_rate:.1f}%)")
    else:
        print("未接收到任何数据")


def demo_export_log():
    """演示 3: 导出日志"""
    print("\n" + "="*70)
    print("演示 3: 导出通信日志")
    print("="*70)
    print("""
这个演示展示如何：
- 监听舵机通信
- 导出为 JSON 格式
- 导出为纯文本格式
    """)
    
    monitor = SerialMonitor(max_frames=500)
    
    port = input("请输入串口号 (例如 /dev/ttyUSB0): ").strip()
    if not port:
        print("跳过此演示")
        return
    
    output_prefix = input("输出文件前缀 (默认 'communication'): ").strip() or "communication"
    
    print(f"启动监听 {port}..., 按 Ctrl+C 停止")
    frame_count = 0
    
    def counter(frame):
        nonlocal frame_count
        frame_count += 1
        if frame_count % 10 == 0:
            print(f"  已捕获 {frame_count} 条帧...")
    
    monitor.start_monitoring(port, on_frame_captured=counter)
    
    try:
        time.sleep(15)
    except KeyboardInterrupt:
        pass
    
    monitor.stop_monitoring()
    
    # 导出
    print(f"\n导出日志...")
    
    json_file = f"{output_prefix}.json"
    txt_file = f"{output_prefix}.txt"
    
    if monitor.export_log(json_file, format="json"):
        print(f"✓ 导出 JSON: {json_file}")
    else:
        print(f"✗ 导出 JSON 失败")
    
    if monitor.export_log(txt_file, format="txt"):
        print(f"✓ 导出纯文本: {txt_file}")
    else:
        print(f"✗ 导出纯文本失败")


def demo_error_detection():
    """演示 4: 错误检测"""
    print("\n" + "="*70)
    print("演示 4: 实时错误检测")
    print("="*70)
    print("""
这个演示展示如何：
- 实时监测通信错误
- 检测 CRC 失败
- 解析舵机错误码
    """)
    
    monitor = SerialMonitor()
    
    error_frames = []
    crc_fail_frames = []
    
    def on_frame(frame: SerialFrame):
        if not frame.is_valid or frame.error_msg:
            error_frames.append(frame)
            print(f"❌ 错误帧: {frame.error_msg}")
        
        if not frame.crc_ok:
            crc_fail_frames.append(frame)
            print(f"⚠️ CRC失败: {frame}")
        
        # 检测舵机错误
        if frame.frame_type == "RSP" and frame.parsed_data:
            if frame.parsed_data.get('error_details'):
                print(f"🚨 舵机报错: {frame.parsed_data['error_details']}")
    
    port = input("请输入串口号 (例如 /dev/ttyUSB0): ").strip()
    if not port:
        print("跳过此演示")
        return
    
    print(f"启动监听 {port}..., 按 Ctrl+C 停止")
    monitor.start_monitoring(port, on_frame_captured=on_frame)
    
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    
    monitor.stop_monitoring()
    
    # 总结
    print(f"\n📊 错误统计:")
    print(f"  错误帧: {len(error_frames)}")
    print(f"  CRC失败: {len(crc_fail_frames)}")
    
    if error_frames:
        print(f"\n❌ 前 3 条错误帧:")
        for frame in error_frames[:3]:
            print(f"  {frame}")


def demo_performance_monitoring():
    """演示 5: 性能监控"""
    print("\n" + "="*70)
    print("演示 5: 性能监控和分析")
    print("="*70)
    print("""
这个演示展示如何：
- 实时监控通信性能
- 计算帧速率和吞吐量
- 生成性能报告
    """)
    
    monitor = SerialMonitor()
    
    port = input("请输入串口号 (例如 /dev/ttyUSB0): ").strip()
    if not port:
        print("跳过此演示")
        return
    
    print(f"启动监听 {port}..., 按 Ctrl+C 停止")
    monitor.start_monitoring(port)
    
    last_count = 0
    last_time = time.time()
    
    try:
        print("\n📊 实时性能监控 (每秒更新):")
        print("-" * 70)
        
        while True:
            time.sleep(1)
            stats = monitor.get_stats()
            current_time = time.time()
            
            # 计算每秒帧数
            frame_diff = stats.total_frames - last_count
            time_diff = current_time - last_time
            fps = frame_diff / time_diff if time_diff > 0 else 0
            
            # 计算错误率
            error_rate = (stats.error_count / stats.total_frames * 100) if stats.total_frames > 0 else 0
            
            print(f"\r[{current_time:.0f}s] "
                  f"帧: {stats.total_frames:5d} "
                  f"速率: {fps:6.1f} fps "
                  f"错误: {error_rate:5.1f}% "
                  f"CRC: {stats.crc_fail_count:3d}", end="", flush=True)
            
            last_count = stats.total_frames
            last_time = current_time
    
    except KeyboardInterrupt:
        pass
    
    monitor.stop_monitoring()
    
    # 最终报告
    print("\n\n📋 性能报告:")
    print("-" * 70)
    stats = monitor.get_stats()
    if stats.total_frames > 0:
        avg_fps = stats.total_frames / stats.elapsed if stats.elapsed > 0 else 0
        error_rate = stats.error_count / stats.total_frames * 100
        crc_fail_rate = stats.crc_fail_count / stats.total_frames * 100
        
        print(f"监听时长: {stats.elapsed:.1f} 秒")
        print(f"总帧数: {stats.total_frames}")
        print(f"平均帧速率: {avg_fps:.1f} fps")
        print(f"发送速率: {stats.tx_count / stats.elapsed:.1f} fps")
        print(f"接收速率: {stats.rx_count / stats.elapsed:.1f} fps")
        print(f"错误率: {error_rate:.2f}%")
        print(f"CRC失败率: {crc_fail_rate:.2f}%")


def main():
    print("""
╔════════════════════════════════════════════════════════════════════╗
║              串口监听工具 - 演示和测试脚本                          ║
╚════════════════════════════════════════════════════════════════════╝

这个脚本展示了如何在代码中使用 SerialMonitor 进行：
1. 基础监听
2. 帧数据分析
3. 导出通信日志
4. 实时错误检测
5. 性能监控

选择一个演示:
    """)
    
    demos = [
        ("基础监听", demo_basic_monitoring),
        ("帧数据分析", demo_frame_analysis),
        ("导出日志", demo_export_log),
        ("错误检测", demo_error_detection),
        ("性能监控", demo_performance_monitoring),
    ]
    
    for i, (name, func) in enumerate(demos, 1):
        print(f"  {i}. {name}")
    
    print(f"  0. 退出")
    
    while True:
        choice = input("\n请选择 (0-5): ").strip()
        
        if choice == "0":
            print("再见！")
            return 0
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(demos):
                demos[idx][1]()
            else:
                print("无效选择")
        except ValueError:
            print("请输入有效的数字")
        except KeyboardInterrupt:
            print("\n中断")
        except Exception as e:
            print(f"错误: {e}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
