package io.github.jiangood.openadmin.framework.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

/**
 * 登录页自助清理会话：查询会话列表。
 */
@Data
public class LoginSessionTicketReq {

    @NotBlank
    @Size(max = 128)
    private String ticket;
}
