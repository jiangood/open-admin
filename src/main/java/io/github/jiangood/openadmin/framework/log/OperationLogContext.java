package io.github.jiangood.openadmin.framework.log;

public final class OperationLogContext {
    private static final ThreadLocal<String> DETAIL = new ThreadLocal<>();

    private OperationLogContext() {
    }

    public static void setDetail(String detail) {
        if (detail == null || detail.isBlank()) {
            DETAIL.remove();
        } else {
            DETAIL.set(detail);
        }
    }

    public static String getDetail() {
        return DETAIL.get();
    }

    static String enter() {
        String previous = DETAIL.get();
        DETAIL.remove();
        return previous;
    }

    static void restore(String previous) {
        if (previous == null) {
            DETAIL.remove();
        } else {
            DETAIL.set(previous);
        }
    }
}
