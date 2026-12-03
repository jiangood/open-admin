package io.github.jiangood.openadmin.framework.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class LoginSessionTicketReq {
    @NotBlank
    @Size(max = 128)
    private String ticket;
}
