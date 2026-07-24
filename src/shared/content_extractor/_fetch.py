"""HTTP-фетч страниц: stdlib + SSL-опции (certifi или insecure для MITM/dev)."""
from __future__ import annotations

import ssl
from urllib.request import Request, urlopen

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)


def _ssl_context(insecure: bool) -> ssl.SSLContext:
    if insecure:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    try:
        import certifi

        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def fetch_html(url: str, *, timeout: float = 20.0, insecure_ssl: bool = False,
               user_agent: str = USER_AGENT) -> str:
    """Скачать страницу и вернуть HTML (декодировано, ошибки игнорируются)."""
    request = Request(url, headers={"User-Agent": user_agent})
    with urlopen(request, timeout=timeout, context=_ssl_context(insecure_ssl)) as response:
        return response.read().decode("utf-8", "ignore")


def fetch_bytes(url: str, *, timeout: float = 30.0, insecure_ssl: bool = False,
                user_agent: str = USER_AGENT, max_bytes: int = 25_000_000) -> bytes:
    """Скачать бинарь (напр. PDF) с ограничением размера (защита от гигантских файлов)."""
    request = Request(url, headers={"User-Agent": user_agent,
                                    "Accept": "application/pdf,application/octet-stream,*/*"})
    with urlopen(request, timeout=timeout, context=_ssl_context(insecure_ssl)) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"файл больше лимита {max_bytes} байт")
    return data
