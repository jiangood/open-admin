package io.github.jiangood.openadmin.util.dto;

import jakarta.validation.constraints.NotNull;
import lombok.Data;

@Data
public class IdReq {
    @NotNull(message = "id不能为空")
    private String id;
}
