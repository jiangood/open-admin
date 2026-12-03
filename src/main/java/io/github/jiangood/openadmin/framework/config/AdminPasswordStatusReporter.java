package io.github.jiangood.openadmin.framework.config;

import io.github.jiangood.openadmin.modules.system.entity.SysUser;
import io.github.jiangood.openadmin.modules.system.service.SysUserService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Slf4j
@Component
@Order(1)
@RequiredArgsConstructor
public class AdminPasswordStatusReporter implements ApplicationRunner {
    private static final String ADMIN_ID = "1";

    private final SysUserService sysUserService;
    private final SeedDataInitializer seedDataInitializer;

    @Override
    public void run(ApplicationArguments args) {
        if (seedDataInitializer.isAdminCreatedThisRun()) {
            return;
        }

        SysUser admin = sysUserService.findById(ADMIN_ID)
                .or(() -> sysUserService.findByAccount("admin"))
                .orElse(null);

        if (admin == null || admin.getLastPasswordChangeTime() != null) {
            return;
        }

        log.warn(PasswordConsoleBanner.renderNotChangedBlock(
                admin.getAccount(), Boolean.TRUE.equals(admin.getEnabled())));
    }
}
