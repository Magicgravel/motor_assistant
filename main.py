"""
J288/S288无刷数字舵机 上位机主界面
依赖: PyQt5, pyserial
"""
import sys
import math
import datetime
import signal
import time

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTabWidget,
    QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout,
    QGroupBox, QLabel, QPushButton, QComboBox,
    QCheckBox, QPlainTextEdit, QSplitter, QStatusBar, QSpinBox,
    QDoubleSpinBox, QFrame, QSlider, QLCDNumber, QSizePolicy,
)
from PyQt5.QtCore import Qt, QTimer, pyqtSlot
from PyQt5.QtGui import QFont, QColor, QPalette, QIcon

from motor_assistant.protocol import (
    pack_command, MotorState, decode_errors, GEAR_RATIO,
    TOR_SCALE, SPD_SCALE, POS_SCALE,
)
from motor_assistant.serial_worker import SerialWorker, list_ports, list_port_infos
from motor_assistant.i18n import t, LANGUAGES


# ═══════════════════════════════════════════════════════════════════════════
#  工具函数
# ═══════════════════════════════════════════════════════════════════════════

def now_str() -> str:
    return datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]


# ═══════════════════════════════════════════════════════════════════════════
#  状态指示灯
# ═══════════════════════════════════════════════════════════════════════════

class Indicator(QLabel):
    """简单圆形状态指示灯"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(16, 16)
        self.set_state(False)

    def set_state(self, on: bool):
        color = "#00CC44" if on else "#CC2200"
        self.setStyleSheet(
            f"background:{color}; border-radius:8px; border:1px solid #555;"
        )


# ═══════════════════════════════════════════════════════════════════════════
#  主窗口
# ═══════════════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._lang = "zh"
        self._last_state: MotorState | None = None
        self._preferred_port = ""
        self._preferred_port_info: dict[str, object] | None = None
        self._auto_connect_enabled = False
        self._auto_probe_retry_at: dict[str, float] = {}
        self._worker = SerialWorker(self)
        self._worker.data_received.connect(self._on_data_received)
        self._worker.log_message.connect(self._on_log_message)
        self._worker.error_occurred.connect(self._on_error)

        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self._auto_send_tick)

        self._auto_conn_timer = QTimer(self)
        self._auto_conn_timer.setInterval(2000)
        self._auto_conn_timer.timeout.connect(self._auto_conn_tick)

        self._control_side = "output"
        self._build_ui()
        self._apply_control_ranges("output")   # 初始选输出端，同步范围/精度
        self._retranslate()
        self._refresh_ports()

    # ────────────────────────────────────────────────────────
    #  UI 构建
    # ────────────────────────────────────────────────────────

    def _build_ui(self):
        self.setMinimumSize(1000, 700)
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setSpacing(6)

        # 顶部工具栏
        root.addLayout(self._build_toolbar())

        # 主体分割
        splitter = QSplitter(Qt.Horizontal)
        root.addWidget(splitter)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setSpacing(6)
        left_layout.addWidget(self._build_connection_group())
        left_layout.addWidget(self._build_control_group())
        left_layout.addStretch()
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setSpacing(6)
        right_layout.addWidget(self._build_status_group())
        right_layout.addWidget(self._build_log_group())
        right_layout.addStretch()
        splitter.addWidget(right)

        splitter.setSizes([480, 580])

        # 状态栏
        self.statusBar().showMessage("")

    def _build_toolbar(self):
        layout = QHBoxLayout()
        layout.setContentsMargins(4, 2, 4, 2)

        self._title_label = QLabel()
        self._title_label.setFont(QFont("Arial", 14, QFont.Bold))
        layout.addWidget(self._title_label)
        layout.addStretch()

        self._lang_label = QLabel()
        layout.addWidget(self._lang_label)
        self._lang_combo = QComboBox()
        for code, name in LANGUAGES.items():
            self._lang_combo.addItem(name, code)
        self._lang_combo.currentIndexChanged.connect(self._on_lang_changed)
        layout.addWidget(self._lang_combo)
        return layout

    # ── 连接面板 ─────────────────────────────────────────────

    def _build_connection_group(self):
        self._grp_conn = QGroupBox()
        layout = QGridLayout(self._grp_conn)

        self._lbl_port  = QLabel(); layout.addWidget(self._lbl_port,  0, 0)
        self._port_combo = QComboBox(); self._port_combo.setMinimumWidth(140)
        self._port_combo.currentTextChanged.connect(self._on_port_selected)
        layout.addWidget(self._port_combo, 0, 1)
        self._btn_refresh = QPushButton()
        self._btn_refresh.clicked.connect(self._refresh_ports)
        layout.addWidget(self._btn_refresh, 0, 2)

        self._lbl_baud  = QLabel(); layout.addWidget(self._lbl_baud,  1, 0)
        self._baud_combo = QComboBox()
        bauds = ["6000000", "4000000", "2000000", "1000000", "921600", "115200"]
        self._baud_combo.addItems(bauds)
        self._baud_combo.setCurrentText("6000000")
        layout.addWidget(self._baud_combo, 1, 1)

        btn_row = QHBoxLayout()
        self._conn_indicator = Indicator()
        btn_row.addStretch()
        btn_row.addWidget(self._conn_indicator)
        self._btn_conn_toggle = QPushButton()
        self._btn_conn_toggle.clicked.connect(self._toggle_connection)
        self._btn_conn_toggle.setMinimumWidth(120)
        btn_row.addWidget(self._btn_conn_toggle)
        btn_row.addStretch()
        layout.addLayout(btn_row, 2, 0, 1, 3)

        self._lbl_conn_status = QLabel("—")
        self._lbl_conn_status.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._lbl_conn_status, 3, 0, 1, 3)
        
        # 回声模式
        # self._chk_echo = QCheckBox()
        # self._chk_echo.setChecked(False)
        # self._chk_echo.stateChanged.connect(
        #     lambda s: self._worker.set_echo_mode(s == Qt.Checked))
        # self._lbl_echo = QLabel()
        # echo_row = QHBoxLayout()
        # echo_row.addWidget(self._lbl_echo)
        # echo_row.addWidget(self._chk_echo)
        # echo_row.addStretch()
        # layout.addLayout(echo_row, 4, 0, 1, 3)
        
        # **回声模式（1-Wire 单总线）** 告诉上位机：发送命令后要不要先丢弃“回显（echo）”数据。

        # - 勾选“回声模式（1-Wire 单总线）”  
        # - 适用于会回显命令的总线/适配器  
        # - 程序会先读掉 20 字节命令回显，再读 26 字节舵机响应

        # - 不勾选  
        # - 适用于不回显命令的适配器  
        # - 程序直接读取 26 字节响应

        # 代码已做自动识别（首包 `FE EE` 视为 echo，`FC EE` 视为响应），所以这个选项主要是给特殊硬件做兼容/手动兜底。
        
        return self._grp_conn

    # ── 控制面板 ─────────────────────────────────────────────

    def _build_control_group(self):
        self._grp_ctrl = QGroupBox()
        layout = QFormLayout(self._grp_ctrl)
        layout.setLabelAlignment(Qt.AlignRight)

        # Motor ID
        self._lbl_motor_id = QLabel()
        self._spin_id = QSpinBox()
        self._spin_id.setRange(0, 15)
        layout.addRow(self._lbl_motor_id, self._spin_id)

        # 工作模式
        self._lbl_mode = QLabel()
        self._combo_mode = QComboBox()
        layout.addRow(self._lbl_mode, self._combo_mode)

        # 超时设置
        self._lbl_timeout = QLabel()
        self._combo_timeout = QComboBox()
        layout.addRow(self._lbl_timeout, self._combo_timeout)

        # 控制端切换（转子端/输出端）
        self._lbl_side = QLabel()
        self._combo_side = QComboBox()
        self._combo_side.addItem("", "rotor")
        self._combo_side.addItem("", "output")
        self._combo_side.setCurrentIndex(1)
        self._combo_side.currentIndexChanged.connect(self._on_control_side_changed)
        layout.addRow(self._lbl_side, self._combo_side)

        sep = QFrame(); sep.setFrameShape(QFrame.HLine)
        layout.addRow(sep)

        # 数值参数
        def make_dspin(lo, hi, dec, step):
            w = QDoubleSpinBox()
            w.setRange(lo, hi)
            w.setDecimals(dec)
            w.setSingleStep(step)
            w.setMinimumWidth(120)
            return w

        self._lbl_tor  = QLabel()
        self._spin_tor = make_dspin(-0.127, 0.127, 5, 0.001)
        layout.addRow(self._lbl_tor, self._spin_tor)

        self._lbl_spd  = QLabel()
        self._spin_spd = make_dspin(-32767.0/SPD_SCALE, 32767.0/SPD_SCALE, 3, 1.0)
        layout.addRow(self._lbl_spd, self._spin_spd)

        self._lbl_pos  = QLabel()
        self._spin_pos = make_dspin(-2147483647/POS_SCALE, 2147483647/POS_SCALE, 4, 0.1)
        layout.addRow(self._lbl_pos, self._spin_pos)

        self._lbl_kpos = QLabel()
        self._spin_kpos = make_dspin(0, 32767.0/1280000, 5, 0.001)
        layout.addRow(self._lbl_kpos, self._spin_kpos)

        self._lbl_kspd = QLabel()
        self._spin_kspd = make_dspin(0, 32767.0/128000000, 6, 0.0001)
        layout.addRow(self._lbl_kspd, self._spin_kspd)

        sep2 = QFrame(); sep2.setFrameShape(QFrame.HLine)
        layout.addRow(sep2)

        # 按钮行
        btn_row1 = QHBoxLayout()
        self._btn_send = QPushButton()
        self._btn_send.clicked.connect(self._on_send)
        self._btn_send.setMinimumHeight(34)
        btn_row1.addWidget(self._btn_send)
        self._btn_broadcast = QPushButton()
        self._btn_broadcast.clicked.connect(self._on_broadcast)
        btn_row1.addWidget(self._btn_broadcast)
        layout.addRow(btn_row1)

        btn_row2 = QHBoxLayout()
        self._btn_clear_timeout = QPushButton()
        self._btn_clear_timeout.clicked.connect(self._on_clear_timeout)
        btn_row2.addWidget(self._btn_clear_timeout)
        btn_row2.addStretch()
        layout.addRow(btn_row2)

        # 自动发送行
        auto_row = QHBoxLayout()
        self._lbl_auto = QLabel()
        self._chk_auto = QCheckBox()
        self._chk_auto.stateChanged.connect(self._on_auto_toggled)
        auto_row.addWidget(self._lbl_auto)
        auto_row.addWidget(self._chk_auto)
        self._lbl_freq = QLabel()
        auto_row.addWidget(self._lbl_freq)
        self._spin_freq = QDoubleSpinBox()
        self._spin_freq.setRange(1, 200)
        self._spin_freq.setValue(50)
        self._spin_freq.setDecimals(1)
        self._spin_freq.setMaximumWidth(70)
        auto_row.addWidget(self._spin_freq)
        layout.addRow(auto_row)

        return self._grp_ctrl

    # ── 状态面板 ─────────────────────────────────────────────

    def _build_status_group(self):
        self._grp_status = QGroupBox()
        g = QGridLayout(self._grp_status)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(3, 1)

        def make_val():
            lbl = QLabel("—")
            lbl.setFont(QFont("Courier New", 10))
            lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            return lbl

        fields = [
            ("_lbl_s_id",     "_val_id"),
            ("_lbl_s_mode",   "_val_mode"),
            ("_lbl_s_timeout", "_val_timeout"),
            ("_lbl_s_temp",   "_val_temp"),
            ("_lbl_s_sensor", "_val_sensor"),
            ("_lbl_s_vol",    "_val_vol"),
            ("_lbl_s_torque", "_val_torque"),
            ("_lbl_s_speed",  "_val_speed"),
            ("_lbl_s_pos",    "_val_pos"),
            ("_lbl_s_outpos", "_val_outpos"),
            ("_lbl_s_crc",    "_val_crc"),
            ("_lbl_s_error",  "_val_error"),
        ]

        for i, (lbl_attr, val_attr) in enumerate(fields):
            row, col_base = divmod(i, 2)
            lbl = QLabel()
            val = make_val()
            setattr(self, lbl_attr, lbl)
            setattr(self, val_attr, val)
            g.addWidget(lbl, row, col_base * 2)
            g.addWidget(val, row, col_base * 2 + 1)

        # 错误信息跟随网格，不独占一行
        self._val_error.setWordWrap(True)
        self._val_error.setMinimumHeight(24)
        self._val_error.setStyleSheet("color: #CC2200;")

        return self._grp_status

    # ── 日志面板 ─────────────────────────────────────────────

    def _build_log_group(self):
        self._grp_log = QGroupBox()
        self._grp_log.setMinimumHeight(386)
        self._grp_log.setMaximumHeight(386)
        layout = QVBoxLayout(self._grp_log)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        self._btn_clear = QPushButton()
        self._btn_clear.clicked.connect(self._on_clear_log)
        btn_row.addWidget(self._btn_clear)
        layout.addLayout(btn_row)

        self._log_view = QPlainTextEdit()
        self._log_view.setReadOnly(True)
        self._log_view.setFont(QFont("Courier New", 9))
        self._log_view.setMaximumBlockCount(500)
        layout.addWidget(self._log_view)
        return self._grp_log

    # ────────────────────────────────────────────────────────
    #  国际化
    # ────────────────────────────────────────────────────────

    def _retranslate(self):
        lang = self._lang
        self.setWindowTitle(t("app_title", lang))
        self._title_label.setText(t("app_title", lang))
        self._lang_label.setText(t("label_language", lang) + ":")

        # 连接
        self._grp_conn.setTitle(t("group_connection", lang))
        self._lbl_port.setText(t("label_port", lang))
        self._lbl_baud.setText(t("label_baud", lang))
        self._btn_refresh.setText(t("btn_refresh", lang))
        # 根据当前连接状态更新切换按钮文字
        if self._worker.is_open():
            self._btn_conn_toggle.setText(t("btn_disconnect", lang))
        elif self._auto_connect_enabled:
            self._btn_conn_toggle.setText(t("btn_stop_auto_connect", lang))
        else:
            self._btn_conn_toggle.setText(t("btn_auto_connect", lang))
        # self._lbl_echo.setText(t("label_echo_mode", lang))

        # 控制
        self._grp_ctrl.setTitle(t("group_control", lang))
        self._lbl_motor_id.setText(t("label_motor_id", lang))
        self._lbl_mode.setText(t("label_mode", lang))
        self._lbl_timeout.setText(t("label_timeout", lang))

        self._combo_mode.clear()
        self._combo_mode.addItem(t("mode_lock", lang), 0)
        self._combo_mode.addItem(t("mode_foc",  lang), 1)

        self._combo_timeout.clear()
        self._combo_timeout.addItem(t("timeout_off", lang), 0)
        self._combo_timeout.addItem(t("timeout_on",  lang), 1)
        self._combo_timeout.setCurrentIndex(1)

        self._lbl_side.setText(t("label_control_side", lang))
        self._combo_side.setItemText(0, t("side_rotor", lang))
        self._combo_side.setItemText(1, t("side_output", lang))

        self._update_control_label_texts()
        self._btn_send.setText(t("btn_send", lang))
        self._btn_broadcast.setText(t("btn_broadcast", lang))
        self._btn_clear_timeout.setText(t("btn_clear_timeout", lang))
        self._lbl_auto.setText(t("label_auto_send", lang))
        self._lbl_freq.setText(t("label_freq", lang))

        # 状态
        self._grp_status.setTitle(t("group_status", lang))
        self._lbl_s_id.setText(t("label_s_id", lang))
        self._lbl_s_mode.setText(t("label_s_mode", lang))
        self._lbl_s_timeout.setText(t("label_s_timeout", lang))
        self._lbl_s_temp.setText(t("label_s_temp", lang))
        self._lbl_s_sensor.setText(t("label_s_sensor", lang))
        self._lbl_s_vol.setText(t("label_s_vol", lang))
        self._update_status_label_texts()
        self._lbl_s_outpos.setText(t("label_s_outpos", lang))
        self._lbl_s_crc.setText(t("label_s_crc", lang))
        self._lbl_s_error.setText(t("label_s_error", lang))

        if self._last_state is not None:
            self._render_state(self._last_state)

        # 日志
        self._grp_log.setTitle(t("group_log", lang))
        self._btn_clear.setText(t("btn_clear_log", lang))

    # ────────────────────────────────────────────────────────
    #  Slots
    # ────────────────────────────────────────────────────────

    @pyqtSlot(int)
    def _on_lang_changed(self, idx: int):
        self._lang = self._lang_combo.itemData(idx)
        self._retranslate()

    def _to_rotor_values(self, side: str, tor: float, spd: float, pos: float, k_pos: float, k_spd: float):
        if side == "output":
            return (
                tor / GEAR_RATIO,
                spd * GEAR_RATIO,
                pos * GEAR_RATIO,
                k_pos / (GEAR_RATIO * GEAR_RATIO),
                k_spd / (GEAR_RATIO * GEAR_RATIO),
            )
        return tor, spd, pos, k_pos, k_spd

    def _from_rotor_values(self, side: str, tor: float, spd: float, pos: float, k_pos: float, k_spd: float):
        if side == "output":
            return (
                tor * GEAR_RATIO,
                spd / GEAR_RATIO,
                pos / GEAR_RATIO,
                k_pos * (GEAR_RATIO * GEAR_RATIO),
                k_spd * (GEAR_RATIO * GEAR_RATIO),
            )
        return tor, spd, pos, k_pos, k_spd

    def _apply_control_ranges(self, side: str):
        tor_max_rotor = 0.127
        spd_max_rotor = 32767.0 / SPD_SCALE
        pos_max_rotor = 2147483647.0 / POS_SCALE
        kpos_max_rotor = 32767.0 / 1280000
        kspd_max_rotor = 32767.0 / 128000000

        if side == "output":
            scale = GEAR_RATIO
            sq = GEAR_RATIO * GEAR_RATIO
            self._spin_tor.setRange(-tor_max_rotor * scale, tor_max_rotor * scale)
            self._spin_tor.setDecimals(3);  self._spin_tor.setSingleStep(0.1)
            self._spin_spd.setRange(-spd_max_rotor / scale, spd_max_rotor / scale)
            self._spin_spd.setDecimals(2);  self._spin_spd.setSingleStep(0.1)
            self._spin_pos.setRange(-pos_max_rotor / scale, pos_max_rotor / scale)
            self._spin_pos.setDecimals(2);  self._spin_pos.setSingleStep(0.1)
            self._spin_kpos.setRange(0, kpos_max_rotor * sq)
            self._spin_kpos.setDecimals(2); self._spin_kpos.setSingleStep(1.0)
            self._spin_kspd.setRange(0, kspd_max_rotor * sq)
            self._spin_kspd.setDecimals(4); self._spin_kspd.setSingleStep(0.01)
        else:
            self._spin_tor.setRange(-tor_max_rotor, tor_max_rotor)
            self._spin_tor.setDecimals(5);  self._spin_tor.setSingleStep(0.001)
            self._spin_spd.setRange(-spd_max_rotor, spd_max_rotor)
            self._spin_spd.setDecimals(3);  self._spin_spd.setSingleStep(1.0)
            self._spin_pos.setRange(-pos_max_rotor, pos_max_rotor)
            self._spin_pos.setDecimals(4);  self._spin_pos.setSingleStep(0.1)
            self._spin_kpos.setRange(0, kpos_max_rotor)
            self._spin_kpos.setDecimals(5); self._spin_kpos.setSingleStep(0.001)
            self._spin_kspd.setRange(0, kspd_max_rotor)
            self._spin_kspd.setDecimals(6); self._spin_kspd.setSingleStep(0.00001)

    def _update_control_label_texts(self):
        lang = self._lang
        side = self._combo_side.currentData() or "rotor"
        side_text = t("side_output", lang) if side == "output" else t("side_rotor", lang)

        self._lbl_tor.setText(f"{t('label_tor_des', lang)} [{side_text}]")
        self._lbl_spd.setText(f"{t('label_spd_des', lang)} [{side_text}]")
        self._lbl_pos.setText(f"{t('label_pos_des', lang)} [{side_text}]")
        self._lbl_kpos.setText(f"{t('label_k_pos', lang)} [{side_text}]")
        self._lbl_kspd.setText(f"{t('label_k_spd', lang)} [{side_text}]")

    def _update_status_label_texts(self):
        lang = self._lang
        side = self._combo_side.currentData() or "rotor"
        side_text = t("side_output", lang) if side == "output" else t("side_rotor", lang)

        self._lbl_s_torque.setText(f"{t('label_generic_torque', lang)} [{side_text}]")
        self._lbl_s_speed.setText(f"{t('label_generic_speed', lang)} [{side_text}]")
        self._lbl_s_pos.setText(f"{t('label_generic_position', lang)} [{side_text}]")

    @pyqtSlot(int)
    def _on_control_side_changed(self, _idx: int):
        old_side = getattr(self, "_control_side", "rotor")
        new_side = self._combo_side.currentData() or "rotor"

        tor_ui = self._spin_tor.value()
        spd_ui = self._spin_spd.value()
        pos_ui = self._spin_pos.value()
        kpos_ui = self._spin_kpos.value()
        kspd_ui = self._spin_kspd.value()

        tor_r, spd_r, pos_r, kpos_r, kspd_r = self._to_rotor_values(
            old_side, tor_ui, spd_ui, pos_ui, kpos_ui, kspd_ui
        )

        self._apply_control_ranges(new_side)
        tor_n, spd_n, pos_n, kpos_n, kspd_n = self._from_rotor_values(
            new_side, tor_r, spd_r, pos_r, kpos_r, kspd_r
        )

        self._spin_tor.setValue(tor_n)
        self._spin_spd.setValue(spd_n)
        self._spin_pos.setValue(pos_n)
        self._spin_kpos.setValue(kpos_n)
        self._spin_kspd.setValue(kspd_n)

        self._control_side = new_side
        self._update_control_label_texts()
        self._update_status_label_texts()
        if self._last_state is not None:
            self._render_state(self._last_state)

    def _normalize_port_info(self, info: dict[str, object] | None) -> dict[str, object] | None:
        if not info:
            return None
        return {
            "device": info.get("device") or "",
            "vid": info.get("vid"),
            "pid": info.get("pid"),
            "serial_number": info.get("serial_number") or "",
            "location": info.get("location") or "",
            "manufacturer": info.get("manufacturer") or "",
            "product": info.get("product") or "",
            "interface": info.get("interface") or "",
        }

    def _port_info_for_device(self, device: str) -> dict[str, object] | None:
        device = device.strip()
        if not device:
            return None
        for info in list_port_infos():
            if info.get("device") == device:
                return self._normalize_port_info(info)
        return None

    def _port_identity_matches(self, info: dict[str, object], target: dict[str, object] | None) -> bool:
        if not target:
            return False

        vid = info.get("vid")
        pid = info.get("pid")
        t_vid = target.get("vid")
        t_pid = target.get("pid")
        if vid != t_vid or pid != t_pid:
            return False

        serial_no = info.get("serial_number") or ""
        target_serial = target.get("serial_number") or ""
        if serial_no and target_serial:
            return serial_no == target_serial

        location = info.get("location") or ""
        target_location = target.get("location") or ""
        if location and target_location:
            return location == target_location

        return False

    def _resolve_preferred_port(self, port_infos: list[dict[str, object]]) -> str:
        for info in port_infos:
            normalized = self._normalize_port_info(info)
            if self._port_identity_matches(normalized, self._preferred_port_info):
                return str(normalized.get("device") or "")

        if self._preferred_port:
            for info in port_infos:
                if info.get("device") == self._preferred_port:
                    return self._preferred_port

        return ""

    def _remember_port_preference(self, port: str):
        port = port.strip()
        if not port:
            return
        self._preferred_port = port
        info = self._port_info_for_device(port)
        if info is not None:
            self._preferred_port_info = info

    def _build_auto_connect_candidates(self, port_infos: list[dict[str, object]]) -> list[str]:
        devices = [str(info.get("device") or "") for info in port_infos if info.get("device")]
        preferred = self._resolve_preferred_port(port_infos)
        selected = self._port_combo.currentText().strip()

        ordered: list[str] = []
        # 优先尝试记住的设备和当前选择，其余串口全部加入扫描
        for port in [preferred, selected, self._preferred_port, *devices]:
            if port and port not in ordered:
                ordered.append(port)

        now = time.monotonic()
        available = set(devices)
        self._auto_probe_retry_at = {
            port: retry_at for port, retry_at in self._auto_probe_retry_at.items()
            if port in available and retry_at > now
        }

        ready = [port for port in ordered if port in available and self._auto_probe_retry_at.get(port, 0.0) <= now]
        if ready:
            return ready
        return [port for port in ordered if port in available]

    def _refresh_ports(self, preferred_port: str | None = None):
        current = preferred_port
        if current is None:
            current = self._preferred_port or self._port_combo.currentText().strip()

        port_infos = list_port_infos()
        ports = [str(info.get("device") or "") for info in port_infos]
        resolved = self._resolve_preferred_port(port_infos) or current

        self._port_combo.blockSignals(True)
        self._port_combo.clear()
        self._port_combo.addItems(ports)

        if resolved and resolved in ports:
            self._port_combo.setCurrentText(resolved)
        else:
            self._port_combo.setCurrentIndex(-1)
        self._port_combo.blockSignals(False)

    def _on_port_selected(self, port: str):
        port = port.strip()
        if not port:
            return
        self._remember_port_preference(port)
        self._auto_probe_retry_at.pop(port, None)
        # 用户手动选择串口 → 直接连接，不做舵机检测
        if self._worker.is_open():
            self._do_disconnect()
        self._set_auto_connect_enabled(False)
        self._do_connect_direct(port)

    def _set_auto_connect_enabled(self, enabled: bool, try_now: bool = False):
        self._auto_connect_enabled = enabled
        if enabled:
            if try_now and not self._worker.is_open():
                self._auto_conn_tick()
            if not self._worker.is_open():
                self._auto_conn_timer.start()
        else:
            self._auto_conn_timer.stop()
            self._btn_conn_toggle.setEnabled(True)
        self._retranslate()

    def _toggle_connection(self):
        if self._worker.is_open():
            self._set_auto_connect_enabled(False)
            self._do_disconnect()
        elif self._auto_connect_enabled:
            self._set_auto_connect_enabled(False)
        else:
            port = self._port_combo.currentText().strip()
            if port:
                self._remember_port_preference(port)
            self._append_log("INFO", t("msg_auto_connect_started", self._lang))
            self._set_auto_connect_enabled(True, try_now=True)

    def _build_probe_command(self, motor_id: int) -> bytes:
        mode = self._combo_mode.currentData()
        if mode is None:
            mode = 1
        return pack_command(motor_id, mode, 0, 0.0, 0.0, 0.0, 0.0, 0.0)

    def _probe_connected_servo(self) -> MotorState | None:
        preferred_id = self._spin_id.value()
        probe_ids = [preferred_id] + [i for i in range(15) if i != preferred_id]

        for motor_id in probe_ids:
            state = self._worker.probe_servo(self._build_probe_command(motor_id))
            if state is not None and state.valid:
                if self._spin_id.value() != state.motor_id:
                    self._spin_id.setValue(state.motor_id)
                    self._append_log("INFO", t("msg_probe_found_id", self._lang, state.motor_id))
                return state
        return None

    def _update_ui_connected(self, port: str):
        """连接成功后统一更新 UI 状态。"""
        self._remember_port_preference(port)
        self._auto_probe_retry_at.pop(port, None)
        self._port_combo.blockSignals(True)
        if self._port_combo.findText(port) >= 0:
            self._port_combo.setCurrentText(port)
        self._port_combo.blockSignals(False)
        self._auto_conn_timer.stop()
        self._conn_indicator.set_state(True)
        self._btn_conn_toggle.setEnabled(True)
        self._btn_conn_toggle.setText(t("btn_disconnect", self._lang))
        msg = t("msg_connect_ok", self._lang, port)
        self._lbl_conn_status.setText(msg)
        self._lbl_conn_status.setStyleSheet("color:#00AA44; font-weight:bold;")
        self._append_log("INFO", msg)
        self.statusBar().showMessage(t("status_connected", self._lang))

    def _do_connect_direct(self, port: str) -> bool:
        """直接连接指定串口，不做舵机协议检测（用于手动选择场景）。"""
        port = port.strip()
        if not port:
            self._append_log("WARN", t("msg_no_port", self._lang))
            return False
        baud = int(self._baud_combo.currentText())
        ok = self._worker.open_port(port, baud)
        if ok:
            self._update_ui_connected(port)
        else:
            self._conn_indicator.set_state(False)
        return ok

    def _do_connect(self, port: str | None = None) -> bool:
        """连接指定串口并做舵机协议检测（用于自动连接场景）。"""
        port = (port or self._port_combo.currentText()).strip()
        if not port:
            self._append_log("WARN", t("msg_no_port", self._lang))
            return False
        baud = int(self._baud_combo.currentText())
        ok = self._worker.open_port(port, baud)
        if ok:
            state = self._probe_connected_servo()
            if state is None:
                self._worker.close_port()
                self._conn_indicator.set_state(False)
                self._btn_conn_toggle.setText(t("btn_stop_auto_connect", self._lang) if self._auto_connect_enabled else t("btn_auto_connect", self._lang))
                msg = t("msg_connect_verify_fail", self._lang, port)
                self._lbl_conn_status.setText(msg)
                self._lbl_conn_status.setStyleSheet("color:#CC2200;")
                self._append_log("WARN", msg)
                self.statusBar().showMessage(t("status_disconnected", self._lang))
                return False

            self._update_ui_connected(port)
            self._render_state(state)
        else:
            self._conn_indicator.set_state(False)
        return ok

    def _do_disconnect(self):
        self._chk_auto.setChecked(False)
        self._worker.close_port()
        self._conn_indicator.set_state(False)
        if self._auto_connect_enabled:
            self._btn_conn_toggle.setText(t("btn_stop_auto_connect", self._lang))
        else:
            self._btn_conn_toggle.setText(t("btn_auto_connect", self._lang))
        msg = t("msg_disconnect_ok", self._lang)
        self._lbl_conn_status.setText(msg)
        self._lbl_conn_status.setStyleSheet("color:#CC2200;")
        self._append_log("INFO", msg)
        self.statusBar().showMessage(t("status_disconnected", self._lang))
        if self._auto_connect_enabled:
            self._auto_conn_timer.start()

    def _auto_conn_tick(self):
        if self._worker.is_open():
            self._auto_conn_timer.stop()
            return

        self._btn_conn_toggle.setEnabled(False)
        QApplication.processEvents()
        try:
            port_infos = list_port_infos()
            target_port = self._resolve_preferred_port(port_infos)
            self._refresh_ports(target_port)

            candidates = self._build_auto_connect_candidates(port_infos)
            if not candidates:
                self._lbl_conn_status.setText(t("msg_auto_connect_no_ports", self._lang))
                self._lbl_conn_status.setStyleSheet("color:#996600;")
                return

            for port in candidates:
                self._lbl_conn_status.setText(t("msg_auto_connecting", self._lang, port))
                self._lbl_conn_status.setStyleSheet("")
                QApplication.processEvents()
                if self._do_connect(port):
                    return
                self._auto_probe_retry_at[port] = time.monotonic() + 5.0

            self._lbl_conn_status.setText(t("msg_auto_connect_scanning", self._lang))
            self._lbl_conn_status.setStyleSheet("color:#996600;")
        finally:
            if not self._worker.is_open():
                self._btn_conn_toggle.setEnabled(True)

    def _on_send(self):
        if not self._worker.is_open():
            self._append_log("WARN", t("msg_not_connected", self._lang))
            return
        try:
            cmd = self._build_command()
        except Exception as e:
            self._append_log("ERROR", t("msg_invalid_input", self._lang, str(e)))
            return
        self._worker.send_command(cmd)

    def _on_broadcast(self):
        if not self._worker.is_open():
            self._append_log("WARN", t("msg_not_connected", self._lang))
            return
        old_id = self._spin_id.value()
        self._spin_id.setValue(15)
        try:
            cmd = self._build_command()
        except Exception as e:
            self._append_log("ERROR", t("msg_invalid_input", self._lang, str(e)))
            self._spin_id.setValue(old_id)
            return
        self._spin_id.setValue(old_id)
        self._worker.send_command(cmd)
        self._append_log("INFO", t("msg_no_response", self._lang))

    def _on_clear_timeout(self):
        if not self._worker.is_open():
            self._append_log("WARN", t("msg_not_connected", self._lang))
            return

        motor_id = self._spin_id.value()
        mode = self._combo_mode.currentData()
        try:
            cmd = pack_command(
                motor_id,
                mode,
                0,
                0.0,
                0.0,
                0.0,
                0.0,
                0.0,
            )
            self._worker.send_command(cmd)
            self._append_log("INFO", t("msg_timeout_clear_sent", self._lang))
        except Exception as e:
            self._append_log("ERROR", t("msg_invalid_input", self._lang, str(e)))

    def _on_auto_toggled(self, state):
        enabled = (state == Qt.Checked)
        freq = self._spin_freq.value()
        self._worker.set_auto_send(enabled, freq)
        if enabled:
            interval_ms = int(1000 / freq)
            self._auto_timer.start(interval_ms)
        else:
            self._auto_timer.stop()

    def _auto_send_tick(self):
        if not self._worker.is_open():
            self._chk_auto.setChecked(False)
            return
        try:
            cmd = self._build_command()
            self._worker.send_command(cmd)
        except Exception:
            pass

    def _build_command(self) -> bytes:
        motor_id  = self._spin_id.value()
        mode      = self._combo_mode.currentData()
        timeout   = self._combo_timeout.currentData()
        tor_des   = self._spin_tor.value()
        spd_des   = self._spin_spd.value()
        pos_des   = self._spin_pos.value()
        k_pos     = self._spin_kpos.value()
        k_spd     = self._spin_kspd.value()

        side = self._combo_side.currentData() or "rotor"
        tor_des, spd_des, pos_des, k_pos, k_spd = self._to_rotor_values(
            side, tor_des, spd_des, pos_des, k_pos, k_spd
        )

        return pack_command(motor_id, mode, timeout, tor_des, spd_des, pos_des, k_pos, k_spd)

    def _render_state(self, state: MotorState):
        lang = self._lang
        side = self._combo_side.currentData() or "rotor"

        mode_str = t("mode_foc", lang) if state.mode == 1 else t("mode_lock", lang)
        self._val_id.setText(str(state.motor_id))
        self._val_mode.setText(mode_str)

        if state.timeout:
            self._val_timeout.setText(t("timeout_triggered", lang))
            self._val_timeout.setStyleSheet("color:#CC2200; font-weight:bold;")
        else:
            self._val_timeout.setText(t("timeout_not_triggered", lang))
            self._val_timeout.setStyleSheet("color:#00AA44;")

        self._val_temp.setText(f"{state.temp} °C")
        self._val_sensor.setText(f"{state.sensor} °C")
        self._val_vol.setText(f"{state.voltage:.2f} V")

        tor = state.torque
        spd = state.speed
        pos = state.position
        if side == "output":
            tor = tor * GEAR_RATIO
            spd = spd / GEAR_RATIO
            pos = pos / GEAR_RATIO

        self._val_torque.setText(f"{tor:.5f} N·m")
        self._val_speed.setText(f"{spd:.4f} rad/s")
        self._val_pos.setText(f"{pos:.4f} rad")

        out_rev = state.out_pos / 8192.0
        self._val_outpos.setText(f"{state.out_pos}  ({out_rev:.4f} rev)")

        self._val_crc.setText(
            t("crc_ok", lang) if state.crc_ok else t("crc_fail", lang)
        )
        self._val_crc.setStyleSheet(
            "color:#00AA44;" if state.crc_ok else "color:#CC2200; font-weight:bold;"
        )

        errors = decode_errors(state.merror, lang)
        if errors:
            self._val_error.setText("\n".join(errors))
            self._val_error.setStyleSheet("color:#CC2200;")
        else:
            self._val_error.setText(t("status_normal", lang))
            self._val_error.setStyleSheet("color:#00AA44;")

    @pyqtSlot(object)
    def _on_data_received(self, state: MotorState):
        self._last_state = state
        self._render_state(state)

    @pyqtSlot(str, str)
    def _on_log_message(self, level: str, text: str):
        # 高频自动发送时只记录 RX/错误，避免日志刷屏
        if self._chk_auto.isChecked() and level == "TX":
            return
        self._append_log(level, text)

    @pyqtSlot(str)
    def _on_error(self, msg: str):
        self._append_log("ERROR", msg)
        self.statusBar().showMessage(f"ERROR: {msg}")

    def _append_log(self, level: str, text: str):
        colors = {
            "TX":    "#2244CC",
            "RX":    "#228833",
            "INFO":  "#555555",
            "WARN":  "#CC7700",
            "ERROR": "#CC2200",
        }
        color = colors.get(level, "#000000")
        ts = now_str()
        line = f"[{ts}] [{level}] {text}"
        self._log_view.appendPlainText(line)

    def _on_clear_log(self):
        self._log_view.clear()

    # ────────────────────────────────────────────────────────
    #  关闭清理
    # ────────────────────────────────────────────────────────

    def closeEvent(self, event):
        self._chk_auto.setChecked(False)
        self._worker.close_port()
        self._worker.quit()
        self._worker.wait(1000)
        event.accept()


# ═══════════════════════════════════════════════════════════════════════════
#  入口
# ═══════════════════════════════════════════════════════════════════════════

def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    def _signal_handler(signum, _frame):
        app.quit()

    signal.signal(signal.SIGINT, _signal_handler)
    signal.signal(signal.SIGTERM, _signal_handler)

    sig_timer = QTimer()
    sig_timer.timeout.connect(lambda: None)
    sig_timer.start(200)

    # Fusion 浅色主题微调
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor(245, 245, 248))
    palette.setColor(QPalette.WindowText, QColor(30, 30, 30))
    palette.setColor(QPalette.Base, QColor(255, 255, 255))
    palette.setColor(QPalette.AlternateBase, QColor(235, 235, 240))
    palette.setColor(QPalette.Button, QColor(220, 220, 228))
    palette.setColor(QPalette.ButtonText, QColor(30, 30, 30))
    palette.setColor(QPalette.Highlight, QColor(66, 133, 244))
    palette.setColor(QPalette.HighlightedText, QColor(255, 255, 255))
    app.setPalette(palette)

    win = MainWindow()
    win.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
