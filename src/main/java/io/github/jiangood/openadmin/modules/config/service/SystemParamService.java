package io.github.jiangood.openadmin.modules.config.service;

import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.modules.config.dto.SystemParamView;
import io.github.jiangood.openadmin.util.DurationTool;
import io.github.jiangood.openadmin.util.IpTool;
import io.github.jiangood.openadmin.util.VersionTool;
import lombok.RequiredArgsConstructor;
import org.springframework.beans.factory.ObjectProvider;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Service;

import javax.sql.DataSource;
import java.lang.management.ManagementFactory;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

@Service
@RequiredArgsConstructor
public class SystemParamService {
    private static final long START_TIME = ManagementFactory.getRuntimeMXBean().getStartTime();

    private static final Pattern URL_PASSWORD = Pattern.compile("(//[^/@:]+):[^/@]*@");

    private static final Pattern PARAM_PASSWORD = Pattern.compile("(?i)(password=)[^;&]*");

    private final SystemProperties systemProperties;
    private final Environment environment;
    private final ObjectProvider<DataSource> dataSourceProvider;

    public List<SystemParamView> items() {
        SystemProperties.FileStorage file = systemProperties.getFile();
        DataSource dataSource = dataSourceProvider.getIfUnique();
        List<SystemParamView> items = new ArrayList<>();
        add(items, SystemParamView.GROUP_RUNTIME, "sys.start-time", "运行时长", uptime());
        add(items, SystemParamView.GROUP_RUNTIME, "sys.network.ipv4", "内网IP", IpTool.getLocalIpv4());
        add(items, SystemParamView.GROUP_RUNTIME, "sys.network.public-ip", "外网IP", IpTool.getPublicIpv4());
        String pool = poolUsage(dataSource);
        if (pool != null) {
            add(items, SystemParamView.GROUP_RUNTIME, "spring.datasource.hikari", "连接池", pool);
        }
        add(items, SystemParamView.GROUP_STARTUP, "spring.datasource.url", "数据库连接", jdbcUrl(dataSource));
        add(items, SystemParamView.GROUP_STARTUP, "sys.maximum-sessions", "最大并发会话数",
                String.valueOf(systemProperties.getMaximumSessions()));
        add(items, SystemParamView.GROUP_STARTUP, "sys.max-sessions-prevents-login", "并发超限策略",
                systemProperties.isMaxSessionsPreventsLogin() ? "阻止新登录（旧会话继续有效）" : "踢出旧会话");
        add(items, SystemParamView.GROUP_STARTUP, "sys.session-idle-time", "会话空闲超时",
                systemProperties.getSessionIdleTime() + " 分钟");
        add(items, SystemParamView.GROUP_STARTUP, "sys.login-lock-max-attempts", "登录失败上限",
                systemProperties.getLoginLockMaxAttempts() + " 次");
        add(items, SystemParamView.GROUP_STARTUP, "sys.login-lock-minutes", "登录锁定时长",
                systemProperties.getLoginLockMinutes() + " 分钟");
        add(items, SystemParamView.GROUP_STARTUP, "sys.file.store-type", "文件存储方式",
                file.getStoreType() == SystemProperties.FileStorage.StoreType.S3 ? "S3 对象存储" : "本地存储");
        add(items, SystemParamView.GROUP_STARTUP, "sys.file.upload-path", "上传目录",
                blankToDash(file.getUploadPath()));
        add(items, SystemParamView.GROUP_STARTUP, "sys.file.clean-temp-minutes", "临时文件清理",
                file.getCleanTempMinutes() + " 分钟");
        add(items, SystemParamView.GROUP_STARTUP, "sys.data-dir", "数据目录",
                blankToDash(systemProperties.getDataDir()));
        add(items, SystemParamView.GROUP_STARTUP, "logging.file.path", "日志目录",
                blankToDash(environment.getProperty("logging.file.path")));
        add(items, SystemParamView.GROUP_VERSION, "sys.app-version", "系统版本",
                VersionTool.getApplicationVersion());
        add(items, SystemParamView.GROUP_VERSION, "sys.framework-version", "框架版本",
                VersionTool.getFrameworkVersion());
        return items;
    }

    private static String uptime() {
        Duration uptime = Duration.ofMillis(Math.max(0, System.currentTimeMillis() - START_TIME));
        String text = DurationTool.format(uptime);
        return text == null || text.isBlank() ? "不到 1 秒" : text;
    }

    private String jdbcUrl(DataSource dataSource) {
        String url = dataSource instanceof HikariDataSource hikari ? hikari.getJdbcUrl() : null;
        if (url == null || url.isBlank()) {
            url = environment.getProperty("spring.datasource.url");
        }
        return blankToDash(maskJdbcUrl(url));
    }

    private String poolUsage(DataSource dataSource) {
        if (!(dataSource instanceof HikariDataSource hikari)) {
            return null;
        }
        HikariPoolMXBean pool = hikari.getHikariPoolMXBean();
        if (pool == null) {
            return null;
        }
        return "活动 " + pool.getActiveConnections()
                + " / 空闲 " + pool.getIdleConnections()
                + " / 上限 " + hikari.getMaximumPoolSize()
                + " / 等待 " + pool.getThreadsAwaitingConnection();
    }

    static String maskJdbcUrl(String url) {
        if (url == null) {
            return null;
        }
        return URL_PASSWORD.matcher(PARAM_PASSWORD.matcher(url).replaceAll("$1***")).replaceAll("$1:***@");
    }

    private static void add(List<SystemParamView> items, String group, String key, String label, String value) {
        items.add(new SystemParamView(key, label, value, group));
    }

    private static String blankToDash(String value) {
        return value == null || value.isBlank() ? "-" : value;
    }
}
