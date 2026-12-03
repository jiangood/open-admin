package io.github.jiangood.openadmin.framework.auth.dto;

import lombok.Data;

import java.time.LocalDateTime;

@Data
public class LoginSessionVO {
    private String id;

    private String ip;

    private boolean innerIp;

    private String userAgent;

    private LocalDateTime loginTime;

    private LocalDateTime lastActiveTime;
}
