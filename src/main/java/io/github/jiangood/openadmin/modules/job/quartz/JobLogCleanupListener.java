package io.github.jiangood.openadmin.modules.job.quartz;

import io.github.jiangood.openadmin.modules.job.service.JobLogCleanupService;
import io.github.jiangood.openadmin.modules.job.service.JobStaleLogSweeper;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.quartz.JobExecutionContext;
import org.quartz.JobExecutionException;
import org.quartz.JobListener;
import org.springframework.boot.quartz.autoconfigure.SchedulerFactoryBeanCustomizer;
import org.springframework.scheduling.quartz.SchedulerFactoryBean;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@RequiredArgsConstructor
public class JobLogCleanupListener implements JobListener, SchedulerFactoryBeanCustomizer {
    private final JobLogCleanupService jobLogCleanupService;
    private final JobStaleLogSweeper jobStaleLogSweeper;

    @Override
    public String getName() {
        return "jobLogCleanup";
    }

    @Override
    public void jobToBeExecuted(JobExecutionContext context) {
    }

    @Override
    public void jobExecutionVetoed(JobExecutionContext context) {
    }

    @Override
    public void jobWasExecuted(JobExecutionContext context, JobExecutionException jobException) {
        try {
            jobStaleLogSweeper.sweep();
        } catch (Exception e) {
            log.warn("触发僵死任务记录清扫失败: {}", e.getMessage());
        }
        try {
            jobLogCleanupService.considerCleanup();
        } catch (Exception e) {
            log.warn("触发任务日志清理失败: {}", e.getMessage());
        }
    }

    @Override
    public void customize(SchedulerFactoryBean schedulerFactoryBean) {
        schedulerFactoryBean.setGlobalJobListeners(this);
    }
}
