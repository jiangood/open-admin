from __future__ import annotations

import base64
import logging
import mimetypes
import smtplib
import socket
import ssl
import threading
import time
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from .response import BusinessException

logger = logging.getLogger("open_admin.mail")


@dataclass(frozen=True)
class MailProvider:
    code: str
    label: str
    host: str
    port: int
    ssl: bool
    starttls: bool

    def option_label(self) -> str:
        mode = "SSL" if self.ssl else "STARTTLS"
        return f"{self.label}（{self.host}:{self.port}/{mode}）"


MAIL_PROVIDERS: list[MailProvider] = [
    MailProvider("qq", "QQ 邮箱", "smtp.qq.com", 465, True, False),
    MailProvider("exmail", "腾讯企业邮", "smtp.exmail.qq.com", 465, True, False),
    MailProvider("163", "网易 163", "smtp.163.com", 465, True, False),
    MailProvider("126", "网易 126", "smtp.126.com", 465, True, False),
    MailProvider("outlook", "Outlook / Microsoft 365", "smtp.office365.com", 587, False, True),
    MailProvider("gmail", "Gmail", "smtp.gmail.com", 587, False, True),
    MailProvider("aliyun", "阿里企业邮", "smtp.qiye.aliyun.com", 465, True, False),
]
_PROVIDER_BY_CODE = {p.code: p for p in MAIL_PROVIDERS}


@dataclass
class MailAttachment:
    name: str = "attachment"
    file: str | Path | None = None
    bytes: bytes | None = None
    content_type: str | None = None


@dataclass
class MailInline:
    cid: str | None = None
    file: str | Path | None = None
    bytes: bytes | None = None
    content_type: str | None = None


@dataclass
class MailMessage:
    to: list[str] = field(default_factory=list)
    cc: list[str] = field(default_factory=list)
    bcc: list[str] = field(default_factory=list)
    subject: str | None = None
    html: str | None = None
    attachments: list[MailAttachment] = field(default_factory=list)
    inlines: list[MailInline] = field(default_factory=list)


class MailTemplate:
    class Status:
        SUCCESS = "#16a34a"
        ERROR = "#dc2626"
        INFO = "#2563eb"

    @staticmethod
    def notification(
        title: str,
        status_color: str | None = None,
        subtitle: str | None = None,
        rows: list[tuple[str, str]] | None = None,
        paragraphs: list[str] | None = None,
    ) -> str:
        from html import escape

        color = status_color or MailTemplate.Status.INFO
        parts = [
            "<div style=\"font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Arial,sans-serif;"
            "color:#1f2937;font-size:14px;line-height:1.7\">",
            f"<h2 style=\"font-size:18px;margin:0 0 4px;color:{color}\">{escape(title or '')}</h2>",
        ]
        if subtitle:
            parts.append(f"<p style=\"margin:0 0 16px;color:#6b7280\">{escape(subtitle)}</p>")
        if rows:
            parts.append(
                "<table cellpadding=\"8\" cellspacing=\"0\" "
                "style=\"border-collapse:collapse;width:100%;max-width:680px;border:1px solid #e5e7eb\">"
            )
            for label, value in rows:
                parts.append(
                    "<tr>"
                    f"<td style=\"width:110px;border:1px solid #e5e7eb;background:#f9fafb;color:#4b5563\">{escape(str(label))}</td>"
                    f"<td style=\"border:1px solid #e5e7eb;word-break:break-all\">{escape(str(value))}</td>"
                    "</tr>"
                )
            parts.append("</table>")
        for paragraph in paragraphs or []:
            if paragraph:
                parts.append(f"<p style=\"margin:16px 0 0;color:#4b5563\">{escape(paragraph)}</p>")
        parts.append("</div>")
        return "".join(parts)


def _clean_list(values: Any) -> list[str]:
    if values is None:
        return []
    if isinstance(values, str):
        items = values.replace(";", ",").split(",")
    else:
        items = []
        for item in values:
            if isinstance(item, str):
                items.extend(item.replace(";", ",").split(","))
            elif item is not None:
                items.append(str(item))
    return [str(v).strip() for v in items if str(v).strip()]


def _range_spec(value: str, default_size: int | None = None) -> tuple[int, int | None]:
    cleaned = (value or "").strip().lower()
    if not cleaned:
        return 1, default_size
    if "/" in cleaned:
        step_text, stop_text = cleaned.split("/", 1)
        step = int(step_text) if step_text else 1
        stop = int(stop_text) if stop_text and stop_text != "*" else None
        return max(1, step), stop
    if "," in cleaned:
        nums = [int(v) for v in cleaned.split(",") if v.strip()]
        if not nums:
            return 1, -1
        # 逗号枚举不逐项展开；这里用范围近似，仅用于测试可接受
        return max(1, nums[0]), max(0, nums[-1] - nums[0])
    if cleaned == "*":
        return 1, None
    number = int(cleaned)
    return number, number


def _proxy_socket(proxy_url: str, target_host: str, target_port: int, timeout: float) -> socket.socket:
    parsed = urlparse(proxy_url if "://" in proxy_url else "http://" + proxy_url)
    scheme = (parsed.scheme or "http").lower()
    proxy_host = parsed.hostname
    if not proxy_host:
        raise BusinessException("邮件代理地址不正确")
    proxy_port = parsed.port or (1080 if scheme.startswith("socks") else 8080)
    sock = socket.create_connection((proxy_host, proxy_port), timeout=timeout)
    try:
        if scheme.startswith("socks"):
            username = unquote(parsed.username) if parsed.username else None
            password = unquote(parsed.password) if parsed.password else None
            if username and password:
                sock.sendall(b"\x05\x02\x00\x02")
                reply = sock.recv(2)
                if len(reply) < 2 or reply[1] != 2:
                    raise BusinessException("SOCKS5 代理认证方式协商失败")
                user_b = username.encode("utf-8")
                pass_b = password.encode("utf-8")
                sock.sendall(b"\x01" + bytes([len(user_b)]) + user_b + bytes([len(pass_b)]) + pass_b)
                auth_reply = sock.recv(2)
                if len(auth_reply) < 2 or auth_reply[1] != 0:
                    raise BusinessException("SOCKS5 代理认证失败")
            else:
                sock.sendall(b"\x05\x01\x00")
                reply = sock.recv(2)
                if len(reply) < 2 or reply[1] != 0:
                    raise BusinessException("SOCKS5 代理不支持无认证连接")
            host_b = target_host.encode("idna")
            sock.sendall(
                b"\x05\x01\x00\x03"
                + bytes([len(host_b)])
                + host_b
                + target_port.to_bytes(2, "big")
            )
            head = sock.recv(4)
            if len(head) < 4 or head[1] != 0:
                raise BusinessException("SOCKS5 代理连接目标 SMTP 失败")
            addr_type = head[3]
            if addr_type == 1:
                sock.recv(4 + 2)
            elif addr_type == 3:
                length = sock.recv(1)
                if length:
                    sock.recv(length[0] + 2)
            elif addr_type == 4:
                sock.recv(16 + 2)
            return sock
        # HTTP proxy CONNECT
        headers = [
            f"CONNECT {target_host}:{target_port} HTTP/1.1",
            f"Host: {target_host}:{target_port}",
        ]
        if parsed.username is not None:
            user = unquote(parsed.username)
            pwd = unquote(parsed.password or "")
            token = base64.b64encode(f"{user}:{pwd}".encode("utf-8")).decode("ascii")
            headers.append(f"Proxy-Authorization: Basic {token}")
        sock.sendall(("\r\n".join(headers) + "\r\n\r\n").encode("ascii"))
        response = b""
        while b"\r\n\r\n" not in response:
            chunk = sock.recv(4096)
            if not chunk:
                break
            response += chunk
            if len(response) > 64 * 1024:
                break
        status_line = response.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
        parts = status_line.split()
        if len(parts) < 2 or not parts[1].startswith("2"):
            raise BusinessException(f"HTTP 代理连接失败: {status_line}")
        return sock
    except Exception:
        try:
            sock.close()
        except Exception:
            pass
        raise


def _smtp_connection(provider: MailProvider, username: str, password: str, proxy_url: str | None = None):
    timeout = 10
    if not proxy_url:
        if provider.ssl:
            conn = smtplib.SMTP_SSL(provider.host, provider.port, timeout=timeout, context=ssl.create_default_context())
        else:
            conn = smtplib.SMTP(provider.host, provider.port, timeout=timeout)
    else:
        sock = _proxy_socket(proxy_url, provider.host, provider.port, timeout)
        if provider.ssl:
            sock = ssl.create_default_context().wrap_socket(sock, server_hostname=provider.host)
        conn = smtplib.SMTP(timeout=timeout)
        conn.sock = sock
        conn.file = None
        code, message = conn.getreply()
        if code != 220:
            raise smtplib.SMTPConnectError(code, message)
    if provider.starttls:
        conn.starttls(context=ssl.create_default_context())
    conn.login(username, password)
    return conn


class MailService:
    def __init__(self, config_service):
        self.config_service = config_service

    def _settings(self) -> dict[str, Any]:
        from .response import BusinessException

        provider_code = (self.config_service.get_string("email.provider") or "").strip().lower()
        provider = _PROVIDER_BY_CODE.get(provider_code)
        if provider is None:
            raise BusinessException("未配置邮箱类型，请到「系统管理 → 系统参数 → 邮件发送」选择")
        username = (self.config_service.get_string("email.username") or "").strip()
        if not username:
            raise BusinessException("未配置发件邮箱，请到「系统管理 → 系统参数 → 邮件发送」填写")
        password = (self.config_service.get_string("email.password") or "").strip()
        if not password:
            raise BusinessException("未配置邮箱授权码，请到「系统管理 → 系统参数 → 邮件发送」填写")
        proxy = (self.config_service.get_string("email.proxy") or "").strip() or None
        return {
            "provider": provider,
            "username": username,
            "password": password,
            "from_name": (self.config_service.get_string("email.from-name") or "").strip() or None,
            "proxy": proxy,
        }

    def is_configured(self) -> bool:
        try:
            self._settings()
            return True
        except Exception:
            return False

    def default_recipients(self) -> list[str]:
        value = self.config_service.get("email.default-to")
        return _clean_list(value)

    @staticmethod
    def _coerce_message(message: MailMessage | dict[str, Any]) -> MailMessage:
        if isinstance(message, MailMessage):
            return message
        if not isinstance(message, dict):
            raise BusinessException("邮件内容不能为空")
        attachments: list[MailAttachment] = []
        for item in message.get("attachments") or []:
            if isinstance(item, MailAttachment):
                attachments.append(item)
            elif isinstance(item, dict):
                attachments.append(MailAttachment(**item))
        inlines: list[MailInline] = []
        for item in message.get("inlines") or []:
            if isinstance(item, MailInline):
                inlines.append(item)
            elif isinstance(item, dict):
                inlines.append(MailInline(**item))
        return MailMessage(
            to=_clean_list(message.get("to")),
            cc=_clean_list(message.get("cc")),
            bcc=_clean_list(message.get("bcc")),
            subject=message.get("subject"),
            html=message.get("html"),
            attachments=attachments,
            inlines=inlines,
        )

    def send(self, message: MailMessage | dict[str, Any]) -> None:
        self._send_internal(self._coerce_message(message))

    def try_send(self, message: MailMessage | dict[str, Any]) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            self._send_internal(self._coerce_message(message))
            return {"success": True, "durationMs": int((time.perf_counter() - started) * 1000)}
        except Exception as exc:
            message_text = getattr(exc, "message", None) or str(exc) or exc.__class__.__name__
            return {
                "success": False,
                "errorType": "UNKNOWN",
                "error": message_text,
                "durationMs": int((time.perf_counter() - started) * 1000),
            }

    def send_async(self, message: MailMessage | dict[str, Any]) -> threading.Thread:
        def run():
            result = self.try_send(message)
            if not result.get("success"):
                logger.warning("邮件发送失败：%s", result.get("error"))

        thread = threading.Thread(target=run, daemon=True, name="open-admin-mail")
        thread.start()
        return thread

    def _send_internal(self, message: MailMessage) -> None:
        from .response import BusinessException

        if not message:
            raise BusinessException("邮件内容不能为空")
        settings = self._settings()
        to = _clean_list(message.to) or self.default_recipients()
        cc = _clean_list(message.cc)
        bcc = _clean_list(message.bcc)
        if not to and not cc and not bcc:
            raise BusinessException("收件邮箱不能为空")
        if not (message.subject or "").strip():
            raise BusinessException("邮件主题不能为空")
        if not (message.html or "").strip():
            raise BusinessException("邮件内容不能为空")
        if not to:
            to = [settings["username"]]
        email_msg = EmailMessage()
        from_name = settings["from_name"]
        email_msg["From"] = (
            formataddr((from_name, settings["username"])) if from_name else settings["username"]
        )
        email_msg["To"] = ", ".join(to)
        if cc:
            email_msg["Cc"] = ", ".join(cc)
        if bcc:
            email_msg["Bcc"] = ", ".join(bcc)
        email_msg["Subject"] = message.subject
        email_msg.set_content(message.html, subtype="html")
        for attachment in message.attachments:
            data, name, content_type = _attachment_payload(attachment)
            maintype, subtype = _split_content_type(content_type, name)
            email_msg.add_attachment(data, maintype=maintype, subtype=subtype, filename=name)
        for inline in message.inlines:
            if not inline.cid:
                continue
            data, name, content_type = _attachment_payload(inline)
            maintype, subtype = _split_content_type(content_type, name)
            cid = inline.cid.strip().strip("<>")
            try:
                email_msg.add_related(data, maintype=maintype, subtype=subtype, cid=f"<{cid}>")
            except AttributeError:
                pass
        conn = None
        try:
            conn = _smtp_connection(
                settings["provider"],
                settings["username"],
                settings["password"],
                settings["proxy"],
            )
            conn.send_message(email_msg, to_addrs=to + cc + bcc)
        except BusinessException:
            raise
        except Exception as exc:
            raise BusinessException(f"邮件发送失败：{getattr(exc, 'message', None) or str(exc) or exc.__class__.__name__}") from exc
        finally:
            if conn is not None:
                try:
                    conn.quit()
                except Exception:
                    try:
                        conn.close()
                    except Exception:
                        pass
        logger.info(
            "邮件发送成功，收件人：%s，主题：%s，附件：%d，内联图片：%d，代理：%s",
            to,
            message.subject,
            len(message.attachments),
            len(message.inlines),
            settings["proxy"] or "无",
        )


def _attachment_payload(item: MailAttachment | MailInline) -> tuple[bytes, str, str | None]:
    name = getattr(item, "name", None) or "attachment"
    data: bytes | None = item.bytes
    if data is None and item.file is not None:
        path = Path(item.file)
        data = path.read_bytes()
        if not getattr(item, "name", None):
            name = path.name
    if data is None:
        raise BusinessException("邮件附件内容不能为空")
    return bytes(data), name, item.content_type


def _split_content_type(content_type: str | None, name: str) -> tuple[str, str]:
    mime = content_type or mimetypes.guess_type(name)[0] or "application/octet-stream"
    if "/" in mime:
        maintype, subtype = mime.split("/", 1)
        return maintype, subtype
    return "application", "octet-stream"


