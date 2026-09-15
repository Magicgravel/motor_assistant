#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# setup_env.sh - 准备/激活项目虚拟环境
#
# 用法：
#   1) source setup_env.sh        # 激活当前终端
#   2) ./setup_env.sh 或 bash setup_env.sh  # 进入一个已激活环境的新交互 shell
#
# 行为：
#   - 自动识别环境目录：优先 venv，其次 .venv
#   - 都不存在时自动创建 venv（创建前校验 Python >= 3.9）
#   - 创建后自动按 requirements.txt 安装依赖
#   - 已存在的环境若 Python < 3.9，会提示重建并退出
# ---------------------------------------------------------------------------

set -u

# 脚本所在目录（项目根目录）
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 是否以 source 方式执行
if (return 0 2>/dev/null); then
    SOURCED=1
else
    SOURCED=0
fi

REQ_FILE="$SCRIPT_DIR/requirements.txt"

log()  { printf '\033[1;34m[env]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[env]\033[0m %s\n' "$*"; }
err()  { printf '\033[1;31m[env]\033[0m %s\n' "$*" >&2; }

# 判断 Python 是否 >= 3.9
# 用法: py_is_ge_39 <python>
py_is_ge_39() {
    local py="$1"
    "$py" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null
}

# 在系统 PATH 中寻找第一个 Python >= 3.9
find_system_python() {
    local p
    for p in python3 python3.13 python3.12 python3.11 python3.10 python3.9; do
        if command -v "$p" >/dev/null 2>&1 && py_is_ge_39 "$p"; then
            printf '%s' "$p"
            return 0
        fi
    done
    return 1
}

# 识别环境目录：优先 venv，其次 .venv
detect_env_dir() {
    if [ -d "$SCRIPT_DIR/venv" ]; then
        printf '%s' "$SCRIPT_DIR/venv"
    elif [ -d "$SCRIPT_DIR/.venv" ]; then
        printf '%s' "$SCRIPT_DIR/.venv"
    else
        printf '%s' "$SCRIPT_DIR/venv"   # 不存在时默认创建 venv
    fi
}

ENV_DIR="$(detect_env_dir)"
ACTIVATE="$ENV_DIR/bin/activate"
PY_IN_ENV="$ENV_DIR/bin/python"

# ---------------------------------------------------------------------------
# 若环境不存在：创建
# ---------------------------------------------------------------------------
if [ ! -f "$ACTIVATE" ]; then
    log "未找到虚拟环境，准备创建：$ENV_DIR"

    SYSTEM_PY="$(find_system_python)" || {
        err "系统中没有找到 Python >= 3.9。"
        err "请先安装 Python 3.9 或更高版本（如 apt install python3 或 python.org），然后重新运行本脚本。"
        return 1 2>/dev/null || exit 1
    }
    log "使用系统 Python：$SYSTEM_PY ($("$SYSTEM_PY" --version 2>&1))"

    "$SYSTEM_PY" -m venv "$ENV_DIR" || {
        err "创建虚拟环境失败：$ENV_DIR"
        return 1 2>/dev/null || exit 1
    }
    log "虚拟环境创建成功。"

    # 激活并安装依赖
    # shellcheck disable=SC1090
    source "$ACTIVATE"

    if [ -f "$REQ_FILE" ]; then
        log "正在安装依赖（requirements.txt）..."
        if pip install --disable-pip-version-check -r "$REQ_FILE"; then
            log "依赖安装完成。"
        else
            warn "依赖安装出现错误，请稍后手动执行：pip install -r requirements.txt"
        fi
    else
        warn "未找到 requirements.txt，跳过依赖安装。"
    fi
else
    # -----------------------------------------------------------------------
    # 环境已存在：校验 Python 版本
    # -----------------------------------------------------------------------
    if ! py_is_ge_39 "$PY_IN_ENV"; then
        ver="$("$PY_IN_ENV" --version 2>&1)"
        err "现有虚拟环境 $ENV_DIR 的 Python 版本过低：$ver（需要 >= 3.9）。"
        err "请删除或重建该环境后重新运行，例如："
        err "    rm -rf $ENV_DIR"
        err "    source $SCRIPT_DIR/setup_env.sh"
        return 1 2>/dev/null || exit 1
    fi
    log "使用现有虚拟环境：$ENV_DIR"
fi

# ---------------------------------------------------------------------------
# 激活环境
# ---------------------------------------------------------------------------
if [ "$SOURCED" = 1 ]; then
    # 以 source 方式执行：直接激活当前终端
    # shellcheck disable=SC1090
    source "$ACTIVATE"
    log "环境已激活：$(python --version 2>&1)  ->  $(command -v python)"
    log "退出环境请执行：deactivate"
else
    # 直接执行：进入一个“已激活环境”的新交互 shell
    log "进入已激活环境的新交互 shell（退出请输入 exit 或 Ctrl-D）..."
    TMP_RC="$(mktemp /tmp/motor_env_rc.XXXXXX)" || exit 1

    # VS Code 集成终端会把 PROMPT_COMMAND（如 __vsc_prompt_cmd_original）导出到
    # 子 shell，而该函数在子 shell 中未定义。必须**在 source ~/.bashrc 之前**清
    # 除，否则 ~/.bashrc 里的 `export PROMPT_COMMAND="history -a; $PROMPT_COMMAND"`
    # 会把它拼进去，导致每次提示符前报 command not found。
    {
        printf '%s\n' "# temporary rcfile for $SCRIPT_DIR venv"
        printf 'case "${PROMPT_COMMAND:-}" in __vsc_*) unset PROMPT_COMMAND ;; esac\n'
        printf 'if [ -f "$HOME/.bashrc" ]; then source "$HOME/.bashrc"; fi\n'
        printf 'source %q\n' "$ACTIVATE"
        printf 'echo -e "\\033[1;34m[env]\\033[0m 环境已激活：$(python --version 2>&1)  ->  $(command -v python)"\n'
        printf 'rm -f -- %q\n' "$TMP_RC"   # 退出交互 shell 时自清理
    } > "$TMP_RC"

    exec bash --rcfile "$TMP_RC" -i
fi
