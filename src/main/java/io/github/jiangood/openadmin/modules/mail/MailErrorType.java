package io.github.jiangood.openadmin.modules.mail;

public enum MailErrorType {
    NONE,

    INVALID_MESSAGE,

    RECIPIENT_MISSING,

    NOT_CONFIGURED,

    AUTH,

    PROXY,

    NETWORK,

    UNKNOWN
}
