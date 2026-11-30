"""出站 URL 安全校验测试（SSRF 防护）"""
import socket

import pytest

from utils.network_guard import UnsafeUrlError, validate_outbound_url


def _resolver_for(ip: str):
    def _resolver(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))]

    return _resolver


def test_public_address_allowed(monkeypatch):
    monkeypatch.setattr("utils.network_guard.socket.getaddrinfo", _resolver_for("93.184.216.34"))
    url = "https://api.example.com/v1"
    assert validate_outbound_url(url) == url


@pytest.mark.parametrize("ip", ["127.0.0.1", "10.0.0.5", "192.168.1.10", "169.254.1.1", "0.0.0.0"])
def test_private_and_local_addresses_rejected(monkeypatch, ip):
    monkeypatch.setattr("utils.network_guard.socket.getaddrinfo", _resolver_for(ip))
    with pytest.raises(UnsafeUrlError):
        validate_outbound_url("https://internal.example.com/v1")


def test_localhost_name_rejected():
    with pytest.raises(UnsafeUrlError):
        validate_outbound_url("http://localhost:11434/v1")


def test_private_allowed_when_flag_enabled(monkeypatch):
    monkeypatch.setattr("utils.network_guard.socket.getaddrinfo", _resolver_for("127.0.0.1"))
    url = "http://localhost:11434/v1"
    assert validate_outbound_url(url, allow_private=True) == url


def test_dns_failure_rejected(monkeypatch):
    def _raise(host, port, *args, **kwargs):
        raise socket.gaierror("not found")

    monkeypatch.setattr("utils.network_guard.socket.getaddrinfo", _raise)
    with pytest.raises(UnsafeUrlError):
        validate_outbound_url("https://unknown.example.com/v1")


def test_save_mode_skips_dns_but_allows_public_host():
    # 保存阶段不做 DNS 解析，允许填写暂不可解析的公网域名
    url = "https://llm.example.com/v1"
    assert validate_outbound_url(url, resolve=False) == url


def test_save_mode_rejects_private_ip_literal():
    with pytest.raises(UnsafeUrlError):
        validate_outbound_url("http://10.0.0.5/v1", resolve=False)


@pytest.mark.parametrize(
    "url",
    [
        "ftp://api.example.com/v1",
        "https://user:pass@api.example.com/v1",
        "https:///v1",
        "",
    ],
)
def test_invalid_urls_rejected(url):
    with pytest.raises(UnsafeUrlError):
        validate_outbound_url(url)
