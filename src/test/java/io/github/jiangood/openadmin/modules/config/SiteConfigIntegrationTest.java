package io.github.jiangood.openadmin.modules.config;

import io.github.jiangood.openadmin.framework.common.SysCommonController;
import io.github.jiangood.openadmin.modules.config.service.SysConfigService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class SiteConfigIntegrationTest {
    @Autowired
    private SysCommonController sysCommonController;

    @Autowired
    private SysConfigService sysConfigService;

    @AfterEach
    void reset() {
        sysConfigService.reset(null);
    }

    @Test
    @SuppressWarnings("unchecked")
    void siteInfoReflectsRuntimeOverride() {
        Map<String, Object> before = (Map<String, Object>) sysCommonController.siteInfo().getData();
        assertEquals("管理系统", before.get("title"));

        sysConfigService.update(Map.of("sys.title", "新标题", "sys.water-mark", true));

        Map<String, Object> after = (Map<String, Object>) sysCommonController.siteInfo().getData();
        assertEquals("新标题", after.get("title"));
        assertEquals(true, after.get("waterMark"));

        Map<String, Object> config = (Map<String, Object>) after.get("config");
        assertEquals("新标题", config.get("sys.title"));
        assertEquals(true, config.get("sys.water-mark"));

        sysConfigService.reset(java.util.List.of("sys.title", "sys.water-mark"));
        Map<String, Object> reset = (Map<String, Object>) sysCommonController.siteInfo().getData();
        assertEquals("管理系统", reset.get("title"));
        assertEquals(false, reset.get("waterMark"));
    }

    @Test
    @SuppressWarnings("unchecked")
    void loginFooterIsPublicAndVersionExposed() {
        Map<String, Object> before = (Map<String, Object>) sysCommonController.siteInfo().getData();
        assertEquals(null, before.get("loginFooter"));
        assertEquals(true, before.get("version") instanceof String && !((String) before.get("version")).isBlank());

        sysConfigService.update(Map.of("sys.login-footer", "技术支持：open-admin"));

        Map<String, Object> after = (Map<String, Object>) sysCommonController.siteInfo().getData();
        assertEquals("技术支持：open-admin", after.get("loginFooter"));
        Map<String, Object> config = (Map<String, Object>) after.get("config");
        assertEquals("技术支持：open-admin", config.get("sys.login-footer"));

        sysConfigService.reset(java.util.List.of("sys.login-footer"));
        Map<String, Object> reset = (Map<String, Object>) sysCommonController.siteInfo().getData();
        assertEquals(null, reset.get("loginFooter"));
    }

    @Test
    @SuppressWarnings("unchecked")
    void uiDefaultsArePublicAndOverridable() {
        Map<String, Object> before = (Map<String, Object>) sysCommonController.siteInfo().getData();
        Map<String, Object> configBefore = (Map<String, Object>) before.get("config");
        assertEquals("antd", configBefore.get("sys.ui.theme-preset"));
        assertEquals(true, configBefore.get("sys.ui.tabs-enabled"));
        assertEquals("top_side", configBefore.get("sys.ui.menu-mode"));

        sysConfigService.update(Map.of(
                "sys.ui.theme-preset", "cyan",
                "sys.ui.tabs-enabled", false,
                "sys.ui.menu-mode", "side"));

        Map<String, Object> after = (Map<String, Object>) sysCommonController.siteInfo().getData();
        Map<String, Object> configAfter = (Map<String, Object>) after.get("config");
        assertEquals("cyan", configAfter.get("sys.ui.theme-preset"));
        assertEquals(false, configAfter.get("sys.ui.tabs-enabled"));
        assertEquals("side", configAfter.get("sys.ui.menu-mode"));

        sysConfigService.reset(java.util.List.of("sys.ui.theme-preset", "sys.ui.tabs-enabled", "sys.ui.menu-mode"));
        Map<String, Object> reset = (Map<String, Object>) sysCommonController.siteInfo().getData();
        Map<String, Object> configReset = (Map<String, Object>) reset.get("config");
        assertEquals("antd", configReset.get("sys.ui.theme-preset"));
        assertEquals(true, configReset.get("sys.ui.tabs-enabled"));
        assertEquals("top_side", configReset.get("sys.ui.menu-mode"));
    }
}
