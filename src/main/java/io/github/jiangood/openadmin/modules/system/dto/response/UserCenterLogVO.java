package io.github.jiangood.openadmin.modules.system.dto.response;

import lombok.Data;

import java.time.LocalDateTime;

@Data
public class UserCenterLogVO {
    private String id;

    private String operation;

    private String detail;

    private Boolean success;

    private Integer duration;

    private String ip;

    private LocalDateTime operationTime;
}
