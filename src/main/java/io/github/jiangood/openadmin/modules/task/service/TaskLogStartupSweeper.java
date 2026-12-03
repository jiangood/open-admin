package io.github.jiangood.openadmin.modules.task.service;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
@Slf4j
@RequiredArgsConstructor
public class TaskLogStartupSweeper implements ApplicationRunner {
    private final SysTaskLogService taskLogService;

    @Override
    public void run(ApplicationArguments args) {
        try {
            taskLogService.markInterrupted();
        } catch (Exception e) {
            // 清扫失败不影响启动，下次重启再补
            log.warn("清扫遗留任务记录失败: {}", e.getMessage());
        }
    }
}
