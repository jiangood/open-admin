package io.github.jiangood.openadmin.modules.job.service;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.modules.job.entity.SysJobLog;
import io.github.jiangood.openadmin.modules.job.repository.SysJobLogRepository;
import io.github.jiangood.openadmin.modules.logviewer.service.FileLogService;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;

@Slf4j
@Service
@RequiredArgsConstructor
public class JobLogCleanupService {
    private static final int BATCH_SIZE = 200;

    private final SystemProperties systemProperties;
    private final SysJobLogRepository sysJobLogRepository;
    private final FileLogService fileLogService;
    private final JobLogSizeService jobLogSizeService;

    private volatile String lastCleanupDay;

    private final AtomicBoolean running = new AtomicBoolean(false);

    private ExecutorService executor;

    @PostConstruct
    void initExecutor() {
        executor = Executors.newSingleThreadExecutor(r -> {
            Thread thread = new Thread(r, "job-log-cleanup");
            thread.setDaemon(true);
            return thread;
        });
    }

    @PreDestroy
    void shutdownExecutor() {
        if (executor != null) {
            executor.shutdown();
        }
    }

    public void considerCleanup() {
        if (systemProperties.getJobLogRetainDays() <= 0) {
            return;
        }
        String today = currentDay();
        if (today.equals(lastCleanupDay)) {
            return;
        }
        if (!running.compareAndSet(false, true)) {
            return;
        }
        try {
            runAsync(() -> {
                try {
                    cleanExpiredLogs();
                } catch (Exception e) {
                    log.warn("任务日志清理失败: {}", e.getMessage());
                } finally {
                    running.set(false);
                }
            });
            lastCleanupDay = today;
        } catch (Exception e) {
            running.set(false);
            log.warn("提交任务日志清理失败: {}", e.getMessage());
        }
    }

    String currentDay() {
        return LocalDate.now().toString();
    }

    void runAsync(Runnable task) {
        executor.execute(task);
    }

    private void cleanExpiredLogs() {
        int retainDays = systemProperties.getJobLogRetainDays();
        if (retainDays <= 0) {
            return;
        }

        LocalDateTime deadline = LocalDateTime.now(ZoneId.systemDefault()).minusDays(retainDays);
        int total = 0;
        while (true) {
            List<SysJobLog> batch = sysJobLogRepository
                    .findByUpdateTimeBefore(deadline, PageRequest.of(0, BATCH_SIZE))
                    .getContent();
            if (batch.isEmpty()) {
                break;
            }
            sysJobLogRepository.deleteAll(batch);
            for (SysJobLog jobLog : batch) {
                deleteLogFileQuietly(jobLog.getId());
            }
            total += batch.size();
        }

        if (total > 0) {
            jobLogSizeService.invalidate();
            log.info("任务执行记录清理完成，共删除 {} 条（保留 {} 天）", total, retainDays);
        }
    }

    private void deleteLogFileQuietly(String logId) {
        try {
            fileLogService.deleteLog("job/" + logId);
        } catch (Exception e) {
            log.warn("删除任务日志文件失败: logId={}, {}", logId, e.getMessage());
        }
    }
}
