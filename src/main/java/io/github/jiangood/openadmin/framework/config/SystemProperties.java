package io.github.jiangood.openadmin.framework.config;

import cn.hutool.core.text.CharSequenceUtil;
import io.github.jiangood.openadmin.util.RequestTool;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import lombok.Data;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.context.annotation.Configuration;
import org.springframework.validation.annotation.Validated;

import java.util.List;

@Configuration
@ConfigurationProperties(prefix = SystemProperties.CONFIG_PREFIX)
@Data
@Validated
public class SystemProperties {
    public static final String CONFIG_PREFIX = "sys";

    private String baseUrl;

    private List<String> allowedOrigins;
    private int maximumSessions = 5;
    private boolean maxSessionsPreventsLogin = true;
    private String concurrentLoginMessage = "您的账号已在别处登录，请重新登录";
    private String concurrentLoginBlockedMessage = "该账号已在别处登录，请先退出后再登录";
    @NotBlank(message = "请配置系统标题")
    private String title = "管理系统";
    private String shortTitle;
    private String loginBoxBottomTip;
    private String copyright;
    private boolean waterMark = false;
    private List<String> xssExcludePathList;
    private List<String> loginExcludePathPatterns;
    private String dataDir = "/data";
    private int sessionIdleTime = 180;
    @Min(1)
    private int rememberMeDays = 7;
    private int loginLockMinutes = 5;
    private int loginLockMaxAttempts = 10;
    private boolean jobEnable = true;
    private boolean jobAutoRegister = true;
    private int jobLogRetainDays = 30;
    private int jobLogSizeWarnMb = 1024;
    private boolean printGlobalException = true;

    private boolean migrationDropOldTables = false;

    private FileStorage file = new FileStorage();

    @Data
    public static class FileStorage {
        public enum StoreType {
            LOCAL, S3
        }

        private StoreType storeType = StoreType.LOCAL;

        private String uploadPath = "/home/files";

        private String allowUpload = "docx,xlsx,pdf,png,jpg,jpeg,webp,mp3,mp4,wav,txt";

        private int cleanTempMinutes = 120;

        private S3 s3 = new S3();

        @Data
        public static class S3 {
            private String endpoint;

            private String region = "us-east-1";

            private String accessKey;

            private String secretKey;

            private String bucketName;

            private boolean pathStyleAccess = true;
        }
    }

    public String getBaseUrl() {
        String url = this.baseUrl;
        if (CharSequenceUtil.isEmpty(url)) {
            url = RequestTool.getBaseUrl(RequestTool.currentRequest());
        }
        return url;
    }
}
