package io.github.jiangood.openadmin.framework.config;

import io.github.jiangood.openadmin.util.PasswordTool;

final class PasswordConsoleBanner {
    private static final String THICK = "================================================================";
    private static final String THIN = "----------------------------------------------------------------";

    private PasswordConsoleBanner() {
    }

    static String renderPasswordBlock(String tag, String title, String account, String password) {
        return THICK + nl()
                + "  " + tag + " " + title + nl()
                + THICK + nl()
                + "  ACCOUNT      : " + account + nl()
                + "  NEW PASSWORD : " + password + nl()
                + THIN + nl()
                + "  SAVE THIS PASSWORD NOW. IT WILL NOT BE SHOWN AGAIN." + nl()
                + "  YOU MUST CHANGE IT AFTER THE FIRST LOGIN." + nl()
                + THICK;
    }

    static String renderNotChangedBlock(String account, boolean enabled) {
        return THICK + nl()
                + "  [ADMIN-PASSWORD-CHECK] ADMIN PASSWORD HAS NOT BEEN CHANGED" + nl()
                + THICK + nl()
                + "  ACCOUNT : " + account + nl()
                + "  ENABLED : " + enabled + nl()
                + "  STATUS  : Still using the initial or reset password." + nl()
                + "  ACTION  : Log in and change it, or run with" + nl()
                + "            --reset-admin-password to generate a new one." + nl()
                + "  NOTE    : System-generated passwords start with \"" + PasswordTool.GENERATED_PREFIX + "\"." + nl()
                + THICK;
    }

    static String renderFailureBlock(String tag, String reason) {
        return THICK + nl()
                + "  " + tag + " FAILED" + nl()
                + THICK + nl()
                + "  REASON : " + reason + nl()
                + THICK;
    }

    static void printToStdout(String block) {
        System.out.println();
        System.out.println(block);
        System.out.println();
        System.out.flush();
    }

    static String asciiOrFallback(String message) {
        String fallback = "Unexpected error, see the log output above.";
        if (message == null || message.isEmpty()) {
            return fallback;
        }
        for (int i = 0; i < message.length(); i++) {
            char c = message.charAt(i);
            if (c < 0x20 || c > 0x7E) {
                return fallback;
            }
        }
        return message;
    }

    private static String nl() {
        return System.lineSeparator();
    }
}
