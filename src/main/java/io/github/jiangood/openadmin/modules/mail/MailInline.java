package io.github.jiangood.openadmin.modules.mail;

import java.io.File;

public record MailInline(String cid, File file, byte[] bytes, String contentType) {
    public MailInline {
        cid = normalizeCid(cid);
    }

    public static MailInline of(String cid, File file) {
        return new MailInline(cid, file, null, null);
    }

    public static MailInline of(String cid, File file, String contentType) {
        return new MailInline(cid, file, null, contentType);
    }

    public static MailInline of(String cid, byte[] bytes, String contentType) {
        return new MailInline(cid, null, bytes, contentType);
    }

    static String normalizeCid(String cid) {
        if (cid == null) {
            return null;
        }
        String value = cid.trim();
        if (value.regionMatches(true, 0, "cid:", 0, 4)) {
            value = value.substring(4).trim();
        }
        if (value.length() >= 2 && value.startsWith("<") && value.endsWith(">")) {
            value = value.substring(1, value.length() - 1).trim();
        }
        return value.isEmpty() ? null : value;
    }
}
