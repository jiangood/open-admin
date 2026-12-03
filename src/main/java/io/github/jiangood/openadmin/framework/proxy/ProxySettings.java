package io.github.jiangood.openadmin.framework.proxy;

import cn.hutool.core.util.StrUtil;
import org.springframework.util.Assert;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public record ProxySettings(Type type, String host, Integer port, String username, String password) {
    public static final String PASSWORD_MASK = "***";

    public enum Type {
        NONE, HTTP, SOCKS5;

        public static Type parse(String value) {
            String v = StrUtil.trimToEmpty(value).toUpperCase(Locale.ROOT);
            return switch (v) {
                case "HTTP", "HTTPS" -> HTTP;
                case "SOCKS5", "SOCKS" -> SOCKS5;
                default -> NONE;
            };
        }

        public String code() {
            return name().toLowerCase(Locale.ROOT);
        }
    }

    public static final ProxySettings DISABLED = new ProxySettings(Type.NONE, null, null, null, null);

    public ProxySettings {
        type = type == null ? Type.NONE : type;
        host = StrUtil.trimToNull(host);
        username = StrUtil.trimToNull(username);
        if (port != null && port <= 0) {
            port = null;
        }
    }

    public static ProxySettings disabled() {
        return DISABLED;
    }

    public static ProxySettings of(String type, String host, Integer port, String username, String password) {
        return new ProxySettings(Type.parse(type), host, port, username, password);
    }

    public static ProxySettings parse(String url) {
        String raw = StrUtil.trimToEmpty(url);
        if (raw.isEmpty()) {
            return DISABLED;
        }

        String value = raw.contains("://") ? raw : "http://" + raw;
        int schemeEnd = value.indexOf("://");
        String scheme = value.substring(0, schemeEnd).trim().toLowerCase(Locale.ROOT);
        Type type = switch (scheme) {
            case "http", "https" -> Type.HTTP;
            case "socks", "socks5" -> Type.SOCKS5;
            default -> throw new IllegalArgumentException("代理地址只支持 http:// 或 socks5:// 前缀：" + raw);
        };

        String rest = value.substring(schemeEnd + 3).trim();
        int slash = rest.indexOf('/');
        if (slash >= 0) {
            rest = rest.substring(0, slash).trim();
        }
        Assert.isTrue(!rest.isEmpty(), "代理地址缺少主机，如 http://192.168.1.10:8080");

        String userInfo = null;
        int at = rest.lastIndexOf('@');
        if (at >= 0) {
            userInfo = rest.substring(0, at);
            rest = rest.substring(at + 1).trim();
        }

        String host;
        String portText = null;
        if (rest.startsWith("[")) {
            int close = rest.indexOf(']');
            Assert.isTrue(close > 1, "代理地址格式不正确：" + raw);
            host = rest.substring(1, close).trim();
            String after = rest.substring(close + 1).trim();
            if (!after.isEmpty()) {
                Assert.isTrue(after.startsWith(":"), "代理地址格式不正确：" + raw);
                portText = after.substring(1).trim();
            }
        } else {
            int colon = rest.lastIndexOf(':');
            if (colon >= 0) {
                portText = rest.substring(colon + 1).trim();
                host = rest.substring(0, colon).trim();
            } else {
                host = rest;
            }
        }
        Assert.hasText(host, "代理地址缺少主机，如 http://192.168.1.10:8080");
        Assert.hasText(portText, "代理地址需包含端口，如 http://192.168.1.10:8080");
        int port;
        try {
            port = Integer.parseInt(portText);
        } catch (NumberFormatException e) {
            throw new IllegalArgumentException("代理端口不正确：" + portText);
        }
        Assert.isTrue(port > 0 && port <= 65535, "代理端口不正确：" + portText);

        String username = null;
        String password = null;
        if (StrUtil.isNotBlank(userInfo)) {
            int colon = userInfo.indexOf(':');
            if (colon >= 0) {
                username = percentDecode(userInfo.substring(0, colon));
                password = percentDecode(userInfo.substring(colon + 1));
            } else {
                username = percentDecode(userInfo);
            }
            username = StrUtil.trimToNull(username);
            password = StrUtil.trimToNull(password);
        }

        return new ProxySettings(type, host, port, username, password);
    }

    public boolean enabled() {
        return type != null && type != Type.NONE;
    }

    public boolean configured() {
        return enabled() && StrUtil.isNotBlank(host) && port != null && port > 0;
    }

    public String address() {
        return StrUtil.trimToEmpty(host) + ":" + (port == null ? "" : port);
    }

    public String displayUrl() {
        if (!enabled()) {
            return "";
        }
        StringBuilder sb = new StringBuilder(type == Type.SOCKS5 ? "socks5" : "http").append("://");
        if (StrUtil.isNotBlank(username)) {
            sb.append(percentEncode(username));
            if (password != null) {
                sb.append(':').append(PASSWORD_MASK);
            }
            sb.append('@');
        }
        appendHostPort(sb);
        return sb.toString();
    }

    public String toUrl() {
        if (!enabled()) {
            return "";
        }
        StringBuilder sb = new StringBuilder(type == Type.SOCKS5 ? "socks5" : "http").append("://");
        if (StrUtil.isNotBlank(username)) {
            sb.append(percentEncode(username));
            if (password != null) {
                sb.append(':').append(percentEncode(password));
            }
            sb.append('@');
        }
        appendHostPort(sb);
        return sb.toString();
    }

    public String resolvePassword(String storedPassword) {
        if (StrUtil.isBlank(username)) {
            return null;
        }
        if (password == null || PASSWORD_MASK.equals(password)) {
            return StrUtil.trimToNull(storedPassword);
        }
        return password;
    }

    private void appendHostPort(StringBuilder sb) {
        String h = StrUtil.trimToEmpty(host);
        if (h.contains(":") && !h.startsWith("[")) {
            sb.append('[').append(h).append(']');
        } else {
            sb.append(h);
        }
        if (port != null) {
            sb.append(':').append(port);
        }
    }

    private static String percentDecode(String value) {
        if (value == null || value.indexOf('%') < 0) {
            return value;
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '%' && i + 2 < value.length()) {
                try {
                    out.write(Integer.parseInt(value.substring(i + 1, i + 3), 16));
                    i += 2;
                    continue;
                } catch (NumberFormatException ignored) {
                }
            }
            byte[] bytes = String.valueOf(c).getBytes(StandardCharsets.UTF_8);
            out.write(bytes, 0, bytes.length);
        }
        return out.toString(StandardCharsets.UTF_8);
    }

    private static final char[] HEX = "0123456789ABCDEF".toCharArray();

    private static String percentEncode(String value) {
        if (value == null) {
            return "";
        }
        StringBuilder sb = new StringBuilder();
        for (byte b : value.getBytes(StandardCharsets.UTF_8)) {
            int c = b & 0xFF;
            if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')
                    || c == '-' || c == '.' || c == '_' || c == '~') {
                sb.append((char) c);
            } else {
                sb.append('%').append(HEX[c >> 4]).append(HEX[c & 0x0F]);
            }
        }
        return sb.toString();
    }

    @Override
    public String toString() {
        return "ProxySettings[type=" + type + ", host=" + host + ", port=" + port
                + ", username=" + username + "]";
    }
}
