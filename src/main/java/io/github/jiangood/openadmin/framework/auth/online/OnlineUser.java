package io.github.jiangood.openadmin.framework.auth.online;

import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.Getter;
import lombok.Setter;

import java.io.Serializable;
import java.time.LocalDateTime;

@Getter
@Setter
public class OnlineUser implements Serializable {
    private static final long serialVersionUID = 1L;

    private String id;

    @JsonIgnore
    private String sessionId;

    private String userId;

    private String username;

    private String name;

    private String unitId;
    private String unitName;
    private String orgId;
    private String orgName;

    private String ip;

    private boolean innerIp;

    private String userAgent;

    private LocalDateTime loginTime;

    private LocalDateTime lastActiveTime;

    private String lastOperation;

    private LocalDateTime lastOperationTime;

    private String lastOperationTimeText;

    private boolean current;
}
