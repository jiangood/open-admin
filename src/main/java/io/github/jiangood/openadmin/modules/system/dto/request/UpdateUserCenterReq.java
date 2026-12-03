package io.github.jiangood.openadmin.modules.system.dto.request;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;
import lombok.Data;

@Data
public class UpdateUserCenterReq {
    @Email(message = "邮箱格式不正确")
    @Size(max = 30, message = "邮箱长度不能超过30位")
    private String email;

    @Pattern(regexp = "^$|^1[3-9]\\d{9}$", message = "手机号格式不正确")
    @Size(max = 11, message = "手机号长度不能超过11位")
    private String phone;

    @NotBlank(message = "头像不能为空")
    @Size(max = 255, message = "头像地址过长")
    private String avatar;
}
