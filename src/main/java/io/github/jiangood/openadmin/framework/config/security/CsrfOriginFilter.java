package io.github.jiangood.openadmin.framework.config.security;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.util.ResponseTool;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;
import java.net.URI;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public class CsrfOriginFilter extends OncePerRequestFilter {
    private static final Set<String> MUTATING_METHODS = Set.of("POST", "PUT", "PATCH", "DELETE");
    private static final String REJECT_MESSAGE = "跨站请求被拒绝";

    private final SystemProperties systemProperties;

    public CsrfOriginFilter(SystemProperties systemProperties) {
        this.systemProperties = systemProperties;
    }

    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response, FilterChain filterChain)
            throws ServletException, IOException {
        if (MUTATING_METHODS.contains(request.getMethod().toUpperCase(Locale.ROOT))
                && isApiPath(request)
                && !isRequestAllowed(request)) {
            ResponseTool.response(response, AjaxResult.err(403, REJECT_MESSAGE));
            return;
        }
        filterChain.doFilter(request, response);
    }

    private static boolean isApiPath(HttpServletRequest request) {
        String uri = request.getRequestURI();
        String contextPath = request.getContextPath();
        if (contextPath != null && !contextPath.isEmpty() && uri.startsWith(contextPath)) {
            uri = uri.substring(contextPath.length());
        }
        return "/api".equals(uri) || uri.startsWith("/api/");
    }

    private boolean isRequestAllowed(HttpServletRequest request) {
        String origin = trimToNull(request.getHeader("Origin"));
        String fetchSite = normalizeHeader(request.getHeader("Sec-Fetch-Site"));
        String host = request.getHeader("Host");
        if (origin != null) {
            if (isAllowedOrigin(origin)) {
                return true;
            }
            if ("same-origin".equals(fetchSite)) {
                return true;
            }
            return sameOriginHost(origin, host);
        }
        if ("cross-site".equals(fetchSite) || "same-site".equals(fetchSite)) {
            return false;
        }
        String referer = trimToNull(request.getHeader("Referer"));
        if (referer != null) {
            String refererOrigin = extractOrigin(referer);
            return isAllowedOrigin(refererOrigin) || sameOriginHost(refererOrigin, host);
        }
        return true;
    }

    private boolean isAllowedOrigin(String origin) {
        String normalized = normalizeOrigin(origin);
        if (normalized == null || "null".equals(normalized)) {
            return false;
        }
        List<String> allowedOrigins = systemProperties.getAllowedOrigins();
        if (allowedOrigins == null) {
            return false;
        }
        for (String allowed : allowedOrigins) {
            if (normalized.equals(normalizeOrigin(allowed))) {
                return true;
            }
        }
        return false;
    }

    private static String extractOrigin(String referer) {
        try {
            URI uri = URI.create(referer);
            if (uri.getScheme() == null || uri.getRawAuthority() == null) {
                return null;
            }
            return uri.getScheme() + "://" + uri.getRawAuthority();
        } catch (IllegalArgumentException e) {
            return null;
        }
    }

    private static boolean sameOriginHost(String origin, String hostHeader) {
        if (origin == null || hostHeader == null || hostHeader.isBlank()) {
            return false;
        }
        try {
            URI uri = URI.create(origin);
            String scheme = uri.getScheme();
            String originHost = uri.getHost();
            if (scheme == null || originHost == null) {
                return false;
            }
            String trimmedHost = hostHeader.trim();
            String hostName;
            int hostPort = -1;
            if (trimmedHost.startsWith("[")) {
                int end = trimmedHost.indexOf(']');
                if (end < 0) {
                    return false;
                }
                hostName = trimmedHost.substring(1, end);
                if (trimmedHost.length() > end + 2 && trimmedHost.charAt(end + 1) == ':') {
                    hostPort = Integer.parseInt(trimmedHost.substring(end + 2));
                }
            } else {
                int colon = trimmedHost.indexOf(':');
                if (colon > 0 && colon == trimmedHost.lastIndexOf(':')) {
                    hostName = trimmedHost.substring(0, colon);
                    hostPort = Integer.parseInt(trimmedHost.substring(colon + 1));
                } else {
                    hostName = trimmedHost;
                }
            }
            if (originHost.startsWith("[") && originHost.endsWith("]")) {
                originHost = originHost.substring(1, originHost.length() - 1);
            }
            if (!originHost.equalsIgnoreCase(hostName)) {
                return false;
            }
            int originPort = uri.getPort();
            String lowerScheme = scheme.toLowerCase(Locale.ROOT);
            int defaultPort = "https".equals(lowerScheme) ? 443 : "http".equals(lowerScheme) ? 80 : -1;
            if (originPort > 0 && hostPort > 0) {
                return originPort == hostPort;
            }
            if (originPort > 0) {
                return originPort == defaultPort;
            }
            if (hostPort > 0) {
                return hostPort == defaultPort;
            }
            return true;
        } catch (IllegalArgumentException e) {
            return false;
        }
    }

    private static String normalizeOrigin(String value) {
        String normalized = trimToNull(value);
        if (normalized == null) {
            return null;
        }
        normalized = normalized.toLowerCase(Locale.ROOT);
        while (normalized.endsWith("/")) {
            normalized = normalized.substring(0, normalized.length() - 1);
        }
        return normalized;
    }

    private static String normalizeHeader(String value) {
        String trimmed = trimToNull(value);
        return trimmed == null ? null : trimmed.toLowerCase(Locale.ROOT);
    }

    private static String trimToNull(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
