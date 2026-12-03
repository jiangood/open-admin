package io.github.jiangood.openadmin.util.dto;

import jakarta.validation.constraints.NotBlank;
import lombok.Data;

@Data
public class StringReq {
    @NotBlank(message = "value不能为空")
    private String value;
}
