"""出站 URL 安全校验（SSRF 防护）。

用于用户可配置的外部服务地址（如 LLM Base URL）：
- 仅允许 http/https；
- 解析域名后拒绝 loopback、私网、链路本地、保留地址；
- 本地 Ollama 等内网场景需显式开启 ALLOW_PRIVATE_LLM_ENDPOINTS。
"""
import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeUrlError(ValueError):
    """目标地址被安全策略拒绝。"""


_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain"}


def _ensure_public_address(host: str) -> None:
    """解析域名并确认所有解析结果都是公网地址。"""
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror as exc:
        raise UnsafeUrlError(f"域名无法解析: {host}") from exc

    for info in infos:
        raw_ip = info[4][0]
        try:
            address = ipaddress.ip_address(raw_ip)
        except ValueError as exc:
            raise UnsafeUrlError(f"无法识别的地址: {raw_ip}") from exc
        if not address.is_global:
            raise UnsafeUrlError(f"禁止访问内网或本机地址: {host}")


def validate_outbound_url(
    url: str, *, allow_private: bool = False, resolve: bool = True
) -> str:
    """校验外部服务地址，返回原地址；不合法时抛出 UnsafeUrlError。

    Args:
        url: 待校验地址，如 https://api.openai.com/v1
        allow_private: 是否允许内网/本机地址（本地 Ollama 等场景）
        resolve: 是否解析 DNS。保存配置时可关闭（仅校验语法与本机名），
            真正发起请求时必须开启，防止 DNS 解析到内网地址（SSRF）。
    """
    candidate = (url or "").strip()
    if not candidate:
        raise UnsafeUrlError("地址不能为空")

    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeUrlError("仅支持 http/https 地址")
    host = parsed.hostname
    if not host:
        raise UnsafeUrlError("地址缺少主机名")
    if parsed.username or parsed.password:
        raise UnsafeUrlError("地址中不允许包含用户名或密码")

    if allow_private:
        return candidate
    if host.lower() in _BLOCKED_HOSTNAMES:
        raise UnsafeUrlError(f"禁止访问内网或本机地址: {host}")

    if not resolve:
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            return candidate
        if not address.is_global:
            raise UnsafeUrlError(f"禁止访问内网或本机地址: {host}")
        return candidate

    _ensure_public_address(host)
    return candidate
