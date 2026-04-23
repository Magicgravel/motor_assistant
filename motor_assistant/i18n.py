"""
国际化支持 — 中文 / English / 日本語
"""

LANGUAGES = {
    "zh": "中文",
    "en": "English",
    "ja": "日本語",
}

STRINGS: dict[str, dict[str, str]] = {
    # ── 窗口 / 标题 ──────────────────────────────────────────
    "app_title": {
        "zh": "J288/S288 无刷数字舵机",
        "en": "Servo Motor Control",
        "ja": "サーボモータ制御ソフトウェア",
    },
    # ── 连接面板 ─────────────────────────────────────────────
    "group_connection": {
        "zh": "串口连接",
        "en": "Serial Connection",
        "ja": "シリアル接続",
    },
    "label_port": {
        "zh": "端口",
        "en": "Port",
        "ja": "ポート",
    },
    "label_baud": {
        "zh": "波特率",
        "en": "Baud Rate",
        "ja": "ボーレート",
    },
    "btn_refresh": {
        "zh": "刷新",
        "en": "Refresh",
        "ja": "更新",
    },
    "btn_connect": {
        "zh": "连接",
        "en": "Connect",
        "ja": "接続",
    },
    "btn_disconnect": {
        "zh": "断开",
        "en": "Disconnect",
        "ja": "切断",
    },
    "btn_auto_connect": {
        "zh": "自动连接",
        "en": "Auto-connect",
        "ja": "自動接続",
    },
    "btn_stop_auto_connect": {
        "zh": "停止自动连接",
        "en": "Stop Auto-connect",
        "ja": "自動接続を停止",
    },
    "label_auto_connect": {
        "zh": "自动连接",
        "en": "Auto-connect",
        "ja": "自動接続",
    },
    "msg_auto_connecting": {
        "zh": "自动连接中: {}",
        "en": "Auto-connecting: {}",
        "ja": "自動接続中: {}",
    },
    "msg_auto_connect_no_target": {
        "zh": "自动连接未指定目标串口，请先手动选择一次串口",
        "en": "No target port selected for auto-connect. Please choose a port first.",
        "ja": "自動接続の対象ポートが未選択です。先にポートを選択してください。",
    },
    "msg_auto_connect_wait_port": {
        "zh": "等待目标串口出现: {}",
        "en": "Waiting for target port: {}",
        "ja": "対象ポート待機中: {}",
    },
    "msg_auto_connect_wait_device": {
        "zh": "等待已记住的串口设备重新出现",
        "en": "Waiting for the remembered serial device to reappear",
        "ja": "記憶したシリアル機器の再接続を待機中",
    },
    "msg_auto_connect_select_port": {
        "zh": "请先在串口列表中选择一个串口，再进行连接尝试",
        "en": "Select a serial port first, then start the connection attempt.",
        "ja": "先にシリアルポートを選択してから接続を開始してください。",
    },
    "msg_auto_connect_no_ports": {
        "zh": "未发现任何串口，等待设备接入",
        "en": "No serial ports found. Waiting for device.",
        "ja": "シリアルポートが見つかりません。デバイスの接続を待機中。",
    },
    "msg_auto_connect_scanning": {
        "zh": "未发现可通信的舵机，稍后继续重试",
        "en": "No responding servo found. Will retry shortly.",
        "ja": "応答するサーボが見つかりません。しばらくして再試行します。",
    },
    "msg_auto_connect_started": {
        "zh": "开始自动扫描，尝试连接舵机串口...",
        "en": "Starting auto-scan for servo serial port...",
        "ja": "サーボのシリアルポートを自動スキャン中...",
    },
    "status_connected": {
        "zh": "已连接",
        "en": "Connected",
        "ja": "接続中",
    },
    "status_disconnected": {
        "zh": "未连接",
        "en": "Disconnected",
        "ja": "未接続",
    },
    # ── 控制面板 ─────────────────────────────────────────────
    "group_control": {
        "zh": "控制参数",
        "en": "Control Parameters",
        "ja": "制御パラメータ",
    },
    "label_motor_id": {
        "zh": "舵机 ID",
        "en": "Motor ID",
        "ja": "モータ ID",
    },
    "label_mode": {
        "zh": "工作模式",
        "en": "Work Mode",
        "ja": "動作モード",
    },
    "mode_lock": {
        "zh": "0-锁定",
        "en": "0-Lock",
        "ja": "0-ロック",
    },
    "mode_foc": {
        "zh": "1-FOC闭环",
        "en": "1-FOC Closed Loop",
        "ja": "1-FOCクローズドループ",
    },
    "label_timeout": {
        "zh": "超时保护",
        "en": "Timeout Protection",
        "ja": "タイムアウト保護",
    },
    "label_control_side": {
        "zh": "控制端",
        "en": "Control Side",
        "ja": "制御側",
    },
    "side_rotor": {
        "zh": "转子端",
        "en": "Rotor Side",
        "ja": "ロータ側",
    },
    "side_output": {
        "zh": "输出端",
        "en": "Output Side",
        "ja": "出力端側",
    },
    "timeout_off": {
        "zh": "0-禁用",
        "en": "0-Disable",
        "ja": "0-無効",
    },
    "timeout_on": {
        "zh": "1-启用(1s)",
        "en": "1-Enable(1s)",
        "ja": "1-有効(1s)",
    },
    "label_tor_des": {
        "zh": "期望扭矩 (N·m)",
        "en": "Desired Torque (N·m)",
        "ja": "目標トルク (N·m)",
    },
    "label_spd_des": {
        "zh": "期望速度 (rad/s)",
        "en": "Desired Speed (rad/s)",
        "ja": "目標速度 (rad/s)",
    },
    "label_pos_des": {
        "zh": "期望位置 (rad)",
        "en": "Desired Position (rad)",
        "ja": "目標位置 (rad)",
    },
    "label_k_pos": {
        "zh": "刚度系数 Kp",
        "en": "Position Stiffness Kp",
        "ja": "剛性係数 Kp",
    },
    "label_k_spd": {
        "zh": "阻尼系数 Kd",
        "en": "Speed Damping Kd",
        "ja": "減衰係数 Kd",
    },
    "btn_send": {
        "zh": "发送命令",
        "en": "Send Command",
        "ja": "コマンド送信",
    },
    "label_auto_send": {
        "zh": "循环发送",
        "en": "Auto Send",
        "ja": "自動送信",
    },
    "label_freq": {
        "zh": "频率 (Hz)",
        "en": "Frequency (Hz)",
        "ja": "周波数 (Hz)",
    },
    "btn_broadcast": {
        "zh": "广播 (ID=15)",
        "en": "Broadcast (ID=15)",
        "ja": "ブロードキャスト (ID=15)",
    },
    "btn_clear_timeout": {
        "zh": "清除超时保护",
        "en": "Clear Timeout",
        "ja": "タイムアウト解除",
    },
    # ── 状态面板 ─────────────────────────────────────────────
    "group_status": {
        "zh": "舵机状态",
        "en": "Motor Status",
        "ja": "モータ状態",
    },
    "label_s_id": {
        "zh": "ID",
        "en": "ID",
        "ja": "ID",
    },
    "label_s_mode": {
        "zh": "模式",
        "en": "Mode",
        "ja": "モード",
    },
    "label_s_timeout": {
        "zh": "超时状态",
        "en": "Timeout",
        "ja": "タイムアウト状態",
    },
    "label_s_temp": {
        "zh": "壳体温度 (°C)",
        "en": "Shell Temp (°C)",
        "ja": "筐体温度 (°C)",
    },
    "label_s_sensor": {
        "zh": "绕组温度 (°C)",
        "en": "Winding Temp (°C)",
        "ja": "巻線温度 (°C)",
    },
    "label_s_vol": {
        "zh": "电压 (V)",
        "en": "Voltage (V)",
        "ja": "電圧 (V)",
    },
    "label_s_torque": {
        "zh": "转子扭矩 (N·m)",
        "en": "Rotor Torque (N·m)",
        "ja": "ロータトルク (N·m)",
    },
    "label_s_speed": {
        "zh": "转子速度 (rad/s)",
        "en": "Rotor Speed (rad/s)",
        "ja": "ロータ速度 (rad/s)",
    },
    "label_s_pos": {
        "zh": "转子位置 (rad)",
        "en": "Rotor Position (rad)",
        "ja": "ロータ位置 (rad)",
    },
    "label_generic_torque": {
        "zh": "扭矩 (N·m)",
        "en": "Torque (N·m)",
        "ja": "トルク (N·m)",
    },
    "label_generic_speed": {
        "zh": "速度 (rad/s)",
        "en": "Speed (rad/s)",
        "ja": "速度 (rad/s)",
    },
    "label_generic_position": {
        "zh": "位置 (rad)",
        "en": "Position (rad)",
        "ja": "位置 (rad)",
    },
    "label_s_outpos": {
        "zh": "输出端位置",
        "en": "Output Position",
        "ja": "出力端位置",
    },
    "label_s_error": {
        "zh": "故障码",
        "en": "Error Code",
        "ja": "エラーコード",
    },
    "label_s_crc": {
        "zh": "CRC校验",
        "en": "CRC Check",
        "ja": "CRCチェック",
    },
    "crc_ok": {
        "zh": "通过 ✓",
        "en": "OK ✓",
        "ja": "OK ✓",
    },
    "crc_fail": {
        "zh": "失败 ✗",
        "en": "FAIL ✗",
        "ja": "失敗 ✗",
    },
    "status_normal": {
        "zh": "正常",
        "en": "Normal",
        "ja": "正常",
    },
    "timeout_triggered": {
        "zh": "已触发",
        "en": "Triggered",
        "ja": "発生中",
    },
    "timeout_not_triggered": {
        "zh": "未触发",
        "en": "Not Triggered",
        "ja": "未発生",
    },
    # ── 日志 ─────────────────────────────────────────────────
    "group_log": {
        "zh": "通信日志",
        "en": "Communication Log",
        "ja": "通信ログ",
    },
    "btn_clear_log": {
        "zh": "清空",
        "en": "Clear",
        "ja": "クリア",
    },
    "log_sent": {
        "zh": "发送",
        "en": "TX",
        "ja": "送信",
    },
    "log_recv": {
        "zh": "接收",
        "en": "RX",
        "ja": "受信",
    },
    "log_error": {
        "zh": "错误",
        "en": "ERROR",
        "ja": "エラー",
    },
    "log_info": {
        "zh": "信息",
        "en": "INFO",
        "ja": "情報",
    },
    # ── 单位换算面板 ─────────────────────────────────────────
    "group_convert": {
        "zh": "单位换算（转子↔输出端）",
        "en": "Unit Conversion (Rotor ↔ Output)",
        "ja": "単位変換（ロータ↔出力端）",
    },
    "label_gear": {
        "zh": f"减速比: 288.35",
        "en": f"Gear Ratio: 288.35",
        "ja": f"減速比: 288.35",
    },
    "label_rotor": {
        "zh": "转子端",
        "en": "Rotor Side",
        "ja": "ロータ側",
    },
    "label_output": {
        "zh": "输出端",
        "en": "Output Side",
        "ja": "出力端側",
    },
    "btn_r2o": {
        "zh": "转子 → 输出",
        "en": "Rotor → Output",
        "ja": "ロータ → 出力",
    },
    "btn_o2r": {
        "zh": "输出 → 转子",
        "en": "Output → Rotor",
        "ja": "出力 → ロータ",
    },
    # ── 语言切换 ─────────────────────────────────────────────
    "label_language": {
        "zh": "语言",
        "en": "Language",
        "ja": "言語",
    },
    # ── 提示信息 ─────────────────────────────────────────────
    "msg_no_port": {
        "zh": "请选择串口端口",
        "en": "Please select a serial port",
        "ja": "シリアルポートを選択してください",
    },
    "msg_connect_ok": {
        "zh": "串口连接成功: {}",
        "en": "Connected to: {}",
        "ja": "接続成功: {}",
    },
    "msg_connect_fail": {
        "zh": "连接失败: {}",
        "en": "Connection failed: {}",
        "ja": "接続失敗: {}",
    },
    "msg_connect_verify_fail": {
        "zh": "已打开串口但未检测到舵机响应: {}",
        "en": "Port opened but no servo response was detected: {}",
        "ja": "ポートは開けましたがサーボ応答を確認できませんでした: {}",
    },
    "msg_disconnect_ok": {
        "zh": "串口已断开",
        "en": "Disconnected",
        "ja": "切断しました",
    },
    "msg_not_connected": {
        "zh": "未连接，请先建立串口连接",
        "en": "Not connected. Please connect first.",
        "ja": "未接続です。先に接続してください。",
    },
    "msg_invalid_input": {
        "zh": "输入参数无效: {}",
        "en": "Invalid input: {}",
        "ja": "入力値が無効: {}",
    },
    "msg_crc_err": {
        "zh": "CRC校验错误",
        "en": "CRC verification error",
        "ja": "CRCエラー",
    },
    "msg_timeout": {
        "zh": "接收超时",
        "en": "Receive timeout",
        "ja": "受信タイムアウト",
    },
    "msg_no_response": {
        "zh": "无响应（广播模式不返回数据）",
        "en": "No response (broadcast mode has no return)",
        "ja": "応答なし（ブロードキャストモードは返送なし）",
    },
    "msg_probe_found_id": {
        "zh": "检测到舵机响应，已自动切换电机 ID 为 {}",
        "en": "Servo response detected. Motor ID switched to {}",
        "ja": "サーボ応答を検出したため、モーター ID を {} に切り替えました",
    },
    "msg_timeout_clear_sent": {
        "zh": "已发送清除超时保护命令",
        "en": "Timeout-clear command sent",
        "ja": "タイムアウト解除コマンドを送信しました",
    },
    "label_echo_mode": {
        "zh": "回声模式（1-Wire 单总线）",
        "en": "Echo Mode (1-Wire bus)",
        "ja": "エコーモード（1-Wire バス）",
    },
}


def t(key: str, lang: str, *args) -> str:
    """获取翻译字符串，支持 format 参数"""
    entry = STRINGS.get(key, {})
    text = entry.get(lang, entry.get("en", key))
    if args:
        text = text.format(*args)
    return text
