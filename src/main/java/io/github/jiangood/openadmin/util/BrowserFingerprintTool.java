package io.github.jiangood.openadmin.util;

import jakarta.servlet.http.HttpServletRequest;

public class BrowserFingerprintTool {
    public static final String HEADER = "X-Browser-Fingerprint";

    public static final int MAX_LENGTH = 64;

    private BrowserFingerprintTool() {
    }

    public static String get(HttpServletRequest request) {
        if (request == null) {
            return null;
        }
        return normalize(request.getHeader(HEADER));
    }

    public static String normalize(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        if (trimmed.isEmpty()) {
            return null;
        }
        return trimmed.length() > MAX_LENGTH ? trimmed.substring(0, MAX_LENGTH) : trimmed;
    }
}
