import os

# Тесты не трогают базу демо: состояние банка только в памяти
os.environ["PERSIST_STATE"] = "0"
# Вход на стенд в тестах выключен (его проверяют отдельные тесты, включая его на время теста);
# cookie без Secure — TestClient ходит по http://testserver
os.environ["SITE_AUTH"] = "0"
os.environ["COOKIE_SECURE"] = "0"
os.environ.setdefault("LLM_PROVIDER", "none")

# S6: системный прокси на localhost увёл бы запрос наружу в обход запрета сети — отключаем прокси для всех клиентов
for _proxy_var in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
    os.environ.pop(_proxy_var, None)
os.environ["NO_PROXY"] = os.environ["no_proxy"] = "*"

import asyncio.proactor_events  # noqa: E402
import asyncio.selector_events  # noqa: E402
import ipaddress  # noqa: E402
import socket  # noqa: E402

import pytest  # noqa: E402


# ---------- S6: запрет сети ----------
# Ставится при импорте conftest (до сбора тестов: модули создают клиентов при импорте) и проверяется
# автофикстурой перед каждым тестом. Разрешены только localhost/127.0.0.0/8/::1 — через loopback на Windows
# работают asyncio и socket.socketpair.

class NetworkBlockedError(OSError):
    """S6: в тестах запрещено любое исходящее соединение не на localhost (и DNS внешних имён)."""


_LOCAL_NAMES = {"localhost", "localhost.", "ip6-localhost", "ip6-loopback"}


def _is_local_host(host) -> bool:
    if host is None:
        return True
    if isinstance(host, (bytes, bytearray)):
        host = bytes(host).decode("ascii", "replace")
    host = str(host).strip().lower()
    if host == "" or host in _LOCAL_NAMES:
        return True
    host = host.strip("[]").split("%", 1)[0]
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback


def _check_address(address) -> None:
    if isinstance(address, (str, bytes, bytearray)):  # AF_UNIX — локальный файл
        return
    if isinstance(address, tuple) and address and not _is_local_host(address[0]):
        raise NetworkBlockedError(f"S6: сеть в тестах запрещена — соединение с {address!r}")


def _check_name(host) -> None:
    if not _is_local_host(host):
        raise NetworkBlockedError(f"S6: сеть в тестах запрещена — DNS-запрос {host!r}")


_REAL = {
    "connect": socket.socket.connect,
    "connect_ex": socket.socket.connect_ex,
    "sendto": socket.socket.sendto,
    "getaddrinfo": socket.getaddrinfo,
    "gethostbyname": socket.gethostbyname,
    "gethostbyname_ex": socket.gethostbyname_ex,
    "gethostbyaddr": socket.gethostbyaddr,
    "selector_sock_connect": asyncio.selector_events.BaseSelectorEventLoop.sock_connect,
    "proactor_sock_connect": asyncio.proactor_events.BaseProactorEventLoop.sock_connect,
}


def _guarded_connect(self, address):
    _check_address(address)
    return _REAL["connect"](self, address)


def _guarded_connect_ex(self, address):
    _check_address(address)
    return _REAL["connect_ex"](self, address)


def _guarded_sendto(self, data, *args):
    if args:
        _check_address(args[-1])
    return _REAL["sendto"](self, data, *args)


def _guarded_getaddrinfo(host, *args, **kwargs):
    _check_name(host)
    return _REAL["getaddrinfo"](host, *args, **kwargs)


def _guarded_gethostbyname(host):
    _check_name(host)
    return _REAL["gethostbyname"](host)


def _guarded_gethostbyname_ex(host):
    _check_name(host)
    return _REAL["gethostbyname_ex"](host)


def _guarded_gethostbyaddr(host):
    _check_name(host)
    return _REAL["gethostbyaddr"](host)


async def _guarded_selector_sock_connect(self, sock, address):
    _check_address(address)
    return await _REAL["selector_sock_connect"](self, sock, address)


async def _guarded_proactor_sock_connect(self, sock, address):
    _check_address(address)
    return await _REAL["proactor_sock_connect"](self, sock, address)


_GUARDS = [
    (socket.socket, "connect", _guarded_connect),
    (socket.socket, "connect_ex", _guarded_connect_ex),
    (socket.socket, "sendto", _guarded_sendto),
    (socket, "getaddrinfo", _guarded_getaddrinfo),
    (socket, "gethostbyname", _guarded_gethostbyname),
    (socket, "gethostbyname_ex", _guarded_gethostbyname_ex),
    (socket, "gethostbyaddr", _guarded_gethostbyaddr),
    (asyncio.selector_events.BaseSelectorEventLoop, "sock_connect", _guarded_selector_sock_connect),
    (asyncio.proactor_events.BaseProactorEventLoop, "sock_connect", _guarded_proactor_sock_connect),
]


def install_network_guard() -> None:
    """Ставит (или возвращает, если кто-то снял) запрет сети. Повторный вызов безопасен."""
    for owner, name, guarded in _GUARDS:
        if getattr(owner, name) is not guarded:
            setattr(owner, name, guarded)


def network_guard_installed() -> bool:
    return all(getattr(owner, name) is guarded for owner, name, guarded in _GUARDS)


install_network_guard()

from app.security import access  # noqa: E402
from app.security.ratelimit import limiter  # noqa: E402


@pytest.fixture(autouse=True)
def _no_network():
    """S6: каждый тест идёт с запретом сети — внешнее соединение или DNS падает с NetworkBlockedError (OSError)."""
    install_network_guard()
    yield
    install_network_guard()


@pytest.fixture(autouse=True)
def _fresh_limits():
    """Лимиты частоты считаются на IP, а у TestClient он один — каждый тест начинает с нуля."""
    limiter.clear()
    yield
    limiter.clear()


@pytest.fixture(autouse=True, scope="session")
def _no_stale_sessions():
    yield
    access.reset_all()
