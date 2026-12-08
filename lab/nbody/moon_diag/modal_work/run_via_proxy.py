"""modal_proxy と同じ splice 方式で任意のスクリプトを実行するランナー。

Usage: run_via_proxy.py <script.py>
"""
import runpy
import socket
import sys
from pathlib import Path

_real_gai = socket.getaddrinfo
_REDIRECT = {"api.modal.com", "api.modal2.com"}


def _patched(host, port, family=0, type=0, proto=0, flags=0):
    if host in _REDIRECT:
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", port))]
    return _real_gai(host, port, family, type, proto, flags)


socket.getaddrinfo = _patched
script = sys.argv[1]
sys.argv = [script] + sys.argv[2:]
sys.path.insert(0, str(Path(script).resolve().parent))
runpy.run_path(script, run_name="__main__")
