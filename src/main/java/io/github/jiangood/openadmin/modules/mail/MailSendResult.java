package io.github.jiangood.openadmin.modules.mail;

public record MailSendResult(boolean success, MailErrorType errorType, String error, long elapsedMs) {
    public static MailSendResult ok(long elapsedMs) {
        return new MailSendResult(true, MailErrorType.NONE, null, elapsedMs);
    }

    public static MailSendResult fail(MailErrorType errorType, String error, long elapsedMs) {
        return new MailSendResult(false, errorType, error, elapsedMs);
    }
}
