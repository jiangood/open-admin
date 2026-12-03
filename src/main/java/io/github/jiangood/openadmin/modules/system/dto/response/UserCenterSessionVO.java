package io.github.jiangood.openadmin.modules.system.dto.response;

import lombok.Data;

import java.time.LocalDateTime;

@Data
public class UserCenterSessionVO {
    private String id;

    private String ip;

    private boolean innerIp;

    private String userAgent;

    private LocalDateTime loginTime;

    private LocalDateTime lastActiveTime;

    private boolean current;
}
