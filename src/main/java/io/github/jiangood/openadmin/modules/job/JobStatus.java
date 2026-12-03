package io.github.jiangood.openadmin.modules.job;

import java.util.List;

public enum JobStatus {
    RUNNING("运行中"),

    SUCCESS("成功"),

    PARTIAL("部分成功"),

    SKIPPED("跳过"),

    FAILED("失败"),

    EXCEPTION("异常"),

    CANCELLED("已取消");

    public static final List<JobStatus> FAILURE_STATUSES = List.of(PARTIAL, FAILED, EXCEPTION, CANCELLED);

    private final String label;

    JobStatus(String label) {
        this.label = label;
    }

    public String getLabel() {
        return label;
    }
}
