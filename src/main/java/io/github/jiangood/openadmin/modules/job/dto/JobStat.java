package io.github.jiangood.openadmin.modules.job.dto;

import lombok.Data;

@Data
public class JobStat {
    private long jobCount;

    private long enabledCount;

    private long todayExecuteCount;

    private long todayFailCount;

    private Scheduler scheduler;

    @Data
    public static class Scheduler {
        private String version;

        private String schedulerName;

        private String instanceId;

        private boolean started;

        private boolean standby;

        private String runningSince;

        private long jobsExecuted;

        private int threadPoolSize;

        private String jobStoreClass;

        private boolean persistent;

        private boolean clustered;

        private String error;
    }
}
