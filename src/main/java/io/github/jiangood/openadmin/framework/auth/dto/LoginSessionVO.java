package io.github.jiangood.openadmin.framework.auth.dto;

import lombok.Data;

import java.time.LocalDateTime;

/**
 * 登录页「清理登录设备」列表行。
 * <p>
 * 只暴露展示与操作需要的字段，真实 sessionId、userId 等内部标识不下发。
 */
@Data
public class LoginSessionVO {

    /**
     * 对外暴露的随机标识，用于下线指定会话
     */
    private String id;

    private String ip;

    /**
     * IP 是否属于内网地址，用于前端展示「内网」标记
     */
    private boolean innerIp;

    private String userAgent;

    private LocalDateTime loginTime;

    private LocalDateTime lastActiveTime;
}
