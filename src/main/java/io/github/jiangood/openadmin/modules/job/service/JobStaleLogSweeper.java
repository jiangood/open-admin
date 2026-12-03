package io.github.jiangood.openadmin.modules.job.service;

import io.github.jiangood.openadmin.modules.job.JobStatus;
import io.github.jiangood.openadmin.modules.job.entity.SysJobLog;
import io.github.jiangood.openadmin.modules.job.repository.SysJobLogRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.quartz.JobExecutionContext;
import org.quartz.Scheduler;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Objects;
import java.util.Set;
import java.util.stream.Collectors;

@Slf4j
@Service
@RequiredArgsConstructor
public class JobStaleLogSweeper {
    private final SysJobLogRepository sysJobLogRepository;
    private final ObjectProvider<Scheduler> schedulerProvider;

    @EventListener(ApplicationReadyEvent.class)
    public void onApplicationReady() {
        sweep();
    }

    public void sweep() {
        try {
            Scheduler scheduler = schedulerProvider.getIfAvailable();
            if (scheduler == null) {
                return;
            }
            List<SysJobLog> running = sysJobLogRepository.findByStatus(JobStatus.RUNNING);
            if (running.isEmpty()) {
                return;
            }
            Set<String> executing = scheduler.getCurrentlyExecutingJobs().stream()
                    .map(JobExecutionContext::getFireInstanceId)
                    .filter(Objects::nonNull)
                    .collect(Collectors.toSet());
            List<String> staleIds = running.stream()
                    .filter(log -> log.getFireInstanceId() == null
                            || !executing.contains(log.getFireInstanceId()))
                    .map(SysJobLog::getId)
                    .toList();
            if (staleIds.isEmpty()) {
                return;
            }
            int count = sysJobLogRepository.markStaleByIds(staleIds, JobStatus.EXCEPTION,
                    "执行中断（调度器中已无此任务）", LocalDateTime.now());
            if (count > 0) {
                log.warn("修正 {} 条僵死的运行中执行记录", count);
            }
        } catch (Exception e) {
            log.warn("检查僵死任务记录失败: {}", e.getMessage());
        }
    }
}
