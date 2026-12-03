package io.github.jiangood.openadmin.modules.job.quartz;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.modules.job.BaseJob;
import io.github.jiangood.openadmin.modules.job.JobDescription;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.CommandLineRunner;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@Order(0)
@RequiredArgsConstructor
public class JobAutoRegistrar implements CommandLineRunner {
    private final SystemProperties systemProperties;

    private final JobRegistrationManager registrationManager;

    @Override
    public void run(String... args) {
        if (!systemProperties.isJobEnable()) {
            log.warn("定时任务模块已设置全局关闭，跳过自动注册");
            return;
        }
        if (!systemProperties.isJobAutoRegister()) {
            log.info("定时任务自动注册已关闭");
            return;
        }

        JobRegistrationManager.SyncResult result = registrationManager.sync();
        log.info("定时任务自动注册完成，扫描 {} 个，补建 {} 个", result.scanned(), result.registered());
    }
}
