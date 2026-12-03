package io.github.jiangood.openadmin.modules.task.service;

import cn.hutool.core.util.RandomUtil;
import cn.hutool.core.util.StrUtil;
import io.github.jiangood.openadmin.modules.logviewer.util.TaskLog;
import io.github.jiangood.openadmin.modules.task.entity.SysTaskLog;
import io.github.jiangood.openadmin.modules.task.registry.TaskLogRegistry;
import jakarta.annotation.PreDestroy;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.stereotype.Service;
import org.springframework.util.Assert;

import java.util.concurrent.Executor;
import java.util.regex.Pattern;

@Service
@Slf4j
public class SysTaskExecutor {
    private static final Pattern LOG_ID_PATTERN = Pattern.compile("^[A-Za-z0-9_-]{1,64}$");

    @Resource
    private SysTaskLogService taskLogService;

    @Resource
    private TaskLogRegistry taskLogRegistry;

    private final ThreadPoolTaskExecutor executor;

    public SysTaskExecutor() {
        ThreadPoolTaskExecutor tp = new ThreadPoolTaskExecutor();
        tp.setCorePoolSize(4);
        tp.setMaxPoolSize(16);
        tp.setQueueCapacity(200);
        tp.setThreadNamePrefix("sys-task-");
        tp.setWaitForTasksToCompleteOnShutdown(true);
        tp.setAwaitTerminationSeconds(30);
        tp.initialize();
        this.executor = tp;
    }

    @FunctionalInterface
    public interface TaskWork {
        void run() throws Exception;
    }

    public String submit(String type, String title, TaskWork work) {
        return submit(null, type, title, null, work);
    }

    public String submit(String logId, String type, String title, String permission, TaskWork work) {
        Assert.hasText(type, "任务类型不能为空");
        Assert.hasText(title, "任务标题不能为空");
        Assert.notNull(work, "任务体不能为空");

        String actualLogId = normalizeLogId(logId, type);
        String actualPermission = (permission == null || permission.isBlank()) ? null : permission.trim();
        String triggerUser = taskLogService.currentTriggerUser();

        SysTaskLog existing = taskLogService.findByLogId(actualLogId);
        if (existing != null) {
            if (existing.isRunning()) {
                throw new IllegalStateException("任务正在运行中: " + actualLogId);
            }
            // 已结束记录不允许复用同一 logId，避免覆盖历史与日志歧义
            throw new IllegalStateException("任务记录已存在: " + actualLogId);
        }

        taskLogService.start(actualLogId, type, title, actualPermission, triggerUser);
        taskLogRegistry.start(actualLogId);
        executor.execute(() -> execute(actualLogId, work));
        return actualLogId;
    }

    private String normalizeLogId(String logId, String type) {
        if (StrUtil.isBlank(logId)) {
            return type + "-" + RandomUtil.randomString(16);
        }
        String id = logId.trim();
        Assert.isTrue(LOG_ID_PATTERN.matcher(id).matches(), "logId 不合法（仅允许字母、数字、-、_，长度 1-64）: " + logId);
        return id;
    }

    void execute(String logId, TaskWork work) {
        taskLogRegistry.start(logId);
        TaskLog.bind(taskLogKey(logId));
        boolean success = false;
        String error = null;
        try {
            work.run();
            success = true;
        } catch (Exception e) {
            error = e.getMessage();
            TaskLog.error("任务失败: {}", error, e);
        } catch (Throwable t) {
            error = t.getMessage();
            try {
                TaskLog.error("任务失败: {}", error, t);
            } catch (Throwable ignore) {
                log.error("任务失败且写日志异常: logId={}", logId, t);
            }
        } finally {
            try {
                taskLogService.finish(logId, success, error);
            } catch (Exception e) {
                log.warn("写入任务记录失败: logId={} {}", logId, e.getMessage());
            }
            TaskLog.unbind();
            taskLogRegistry.finish(logId);
        }
    }

    public static String taskLogKey(String logId) {
        return "task/" + logId;
    }

    @PreDestroy
    public void shutdown() {
        executor.shutdown();
    }
}
