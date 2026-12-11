import ctypes
import glob
import json
import logging
import logging.handlers
import os
import subprocess
import sys
import threading
import time

os.environ.setdefault("PYTHONDONTWRITEBYTECODE", "1")
sys.dont_write_bytecode = True

from common.autostart import AUTOSTART_ARGUMENT, TASK_NAME
from common.paths import get_logs_dir
from common.process import WIN_CREATE_NO_WINDOW
from common.protocols import link_from_argv, register_url_schemes, send_link_to_running_instance
from common.version import __version__


def _show_error(text: str) -> None:
    ctypes.windll.user32.MessageBoxW(None, text, "VoidRoute", 0x00000030 | 0x00010000)


def _ensure_admin() -> None:
    if ctypes.windll.shell32.IsUserAnAdmin():
        return
    if AUTOSTART_ARGUMENT in sys.argv[1:]:
        result = subprocess.run(["schtasks", "/Run", "/TN", TASK_NAME], capture_output=True, creationflags=WIN_CREATE_NO_WINDOW)
        if result.returncode != 0:
            _show_error("Не удалось запустить VoidRoute из автозагрузки.\nОткройте приложение вручную и переключите автозагрузку в настройках.")
        sys.exit(result.returncode)
    arguments = sys.argv[1:] if getattr(sys, "frozen", False) else [os.path.abspath(sys.argv[0]), *sys.argv[1:]]
    shell_execute = ctypes.windll.shell32.ShellExecuteW
    shell_execute.restype = ctypes.c_void_p
    result = shell_execute(None, "runas", sys.executable, subprocess.list2cmdline(arguments), os.getcwd(), 1)
    if (result or 0) <= 32:
        _show_error("VoidRoute требует прав администратора.\nПодтвердите запрос UAC при запуске.")
    sys.exit(0)


def _enable_windows_dpi_awareness():
    ctypes.windll.shcore.SetProcessDpiAwareness(2)


def _ensure_single_instance() -> object:
    ERROR_ALREADY_EXISTS = 183
    kernel32 = ctypes.windll.kernel32
    handle = kernel32.CreateMutexW(None, False, "Global\\VoidRoute_SingleInstance_Mutex")
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        MB_OK            = 0x00000000
        MB_ICONWARNING   = 0x00000030
        MB_SETFOREGROUND = 0x00010000
        ctypes.windll.user32.MessageBoxW(
            None,
            "VoidRoute уже запущен.\nЗакройте существующее окно перед запуском нового.",
            "VoidRoute",
            MB_OK | MB_ICONWARNING | MB_SETFOREGROUND,
        )
        sys.exit(0)
    return handle


_LINK = link_from_argv(sys.argv)
if _LINK and send_link_to_running_instance(_LINK):
    sys.exit(0)

_ensure_admin()
_enable_windows_dpi_awareness()
_MUTEX = _ensure_single_instance()


class _JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "time": self.formatTime(record, "%Y-%m-%d %H:%M:%S"),
            "logger": record.name,
            "level": record.levelname,
            "message": record.getMessage(),
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def _setup_logging():
    log_dir = get_logs_dir()

    session_ts = time.strftime("%Y%m%d_%H%M%S")
    log_path   = os.path.join(log_dir, f"voidroute_{session_ts}.log")

    use_json = os.environ.get("VOIDROUTE_LOG_JSON", "").strip() in ("1", "true", "yes")
    if use_json:
        fmt: logging.Formatter = _JsonFormatter()
    else:
        fmt = logging.Formatter(
            "%(asctime)s  %(name)-24s  %(levelname)-8s  %(message)s",
            datefmt="%H:%M:%S",
        )

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for noisy in ("asyncio", "httpx", "httpcore"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    fh = logging.handlers.RotatingFileHandler(
        log_path, encoding="utf-8", maxBytes=5 * 1024 * 1024, backupCount=3,
    )
    fh.setFormatter(fmt)
    root.addHandler(fh)

    all_logs = sorted(
        glob.glob(os.path.join(log_dir, "voidroute_*.log")),
        key=os.path.getmtime,
    )
    for old in all_logs[:-10]:
        os.remove(old)
        for backup in glob.glob(old + ".*"):
            os.remove(backup)

    logging.getLogger("VoidRoute").info(f"Log file: {log_path}")


def _log_unhandled(exc_type, exc, tb):
    logging.getLogger("VoidRoute").critical("Unhandled exception", exc_info=(exc_type, exc, tb))


def _log_unhandled_in_thread(args):
    name = args.thread.name if args.thread else "?"
    logging.getLogger("VoidRoute").critical(
        "Unhandled exception in thread %s", name,
        exc_info=(args.exc_type, args.exc_value, args.exc_traceback),
    )


_setup_logging()
sys.excepthook = _log_unhandled
threading.excepthook = _log_unhandled_in_thread

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import QApplication, QToolTip

from ui.main_window import VoidRouteWindow
from ui.theme import BORDER_LIT, tooltip_palette


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("VoidRoute")
    app.setApplicationVersion(__version__)
    app.setStyle("Fusion")

    base_font = app.font()
    base_font.setStyleStrategy(
        QFont.StyleStrategy.PreferAntialias | QFont.StyleStrategy.NoSubpixelAntialias
    )
    app.setFont(base_font)

    QToolTip.setPalette(tooltip_palette())
    tooltip_font = app.font()
    tooltip_font.setPixelSize(11)
    QToolTip.setFont(tooltip_font)
    app.setEffectEnabled(Qt.UIEffect.UI_FadeTooltip, False)
    app.setEffectEnabled(Qt.UIEffect.UI_AnimateTooltip, False)

    app.setStyleSheet(f"""
        * {{
            font-family: "Segoe UI", "SF Pro Display", -apple-system, sans-serif;
        }}
        *:focus {{
            outline: none;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 4px;
            border-radius: 2px;
        }}
        QScrollBar::handle:vertical {{
            background: {BORDER_LIT};
            border-radius: 2px;
            min-height: 20px;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
    """)

    register_url_schemes()
    win = VoidRouteWindow()
    win.show()
    if _LINK:
        win.open_link(_LINK)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
