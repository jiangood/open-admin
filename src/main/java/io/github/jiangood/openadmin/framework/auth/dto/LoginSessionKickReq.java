package io.github.jiangood.openadmin.framework.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 登录页自助清理会话：下线指定会话。
 */
@Data
public class LoginSessionKickReq {

    @NotBlank
    @Size(max = 128)
    private String ticket;

    @NotBlank
    @Size(max = 64)
    private String id;
}
