package io.github.jiangood.openadmin.modules.job;

public record JobResult(JobStatus status, String message) {
    public static JobResult ok() {
        return new JobResult(JobStatus.SUCCESS, null);
    }

    public static JobResult ok(String message) {
        return new JobResult(JobStatus.SUCCESS, message);
    }

    public static JobResult partial(String message) {
        return new JobResult(JobStatus.PARTIAL, message);
    }

    public static JobResult skip(String message) {
        return new JobResult(JobStatus.SKIPPED, message);
    }

    public static JobResult fail(String message) {
        return new JobResult(JobStatus.FAILED, message);
    }
}
