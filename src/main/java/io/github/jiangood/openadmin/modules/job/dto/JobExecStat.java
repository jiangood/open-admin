package io.github.jiangood.openadmin.modules.job.dto;

import io.github.jiangood.openadmin.modules.job.JobStatus;
import lombok.Data;

@Data
public class JobExecStat {
    private long recordCount;

    private long successCount;

    private long partialCount;

    private long skipCount;

    private long failCount;

    private long exceptionCount;

    private long cancelledCount;

    private long runningCount;

    private String lastBeginTime;

    private String lastEndTime;

    private JobStatus lastStatus;

    private String lastResult;

    private Long lastRunTime;
}
