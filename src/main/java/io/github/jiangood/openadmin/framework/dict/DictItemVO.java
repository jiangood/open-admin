package io.github.jiangood.openadmin.framework.dict;

import lombok.Data;
import lombok.NoArgsConstructor;

@Data
@NoArgsConstructor
public class DictItemVO {
    private String id;
    private String code;
    private String label;
    private String color;
    private Integer seq;
    private String typeCode;
    private String uid;
}
