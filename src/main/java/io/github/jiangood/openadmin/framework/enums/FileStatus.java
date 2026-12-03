package io.github.jiangood.openadmin.framework.enums;

import io.github.jiangood.openadmin.framework.dict.DictItem;
import io.github.jiangood.openadmin.framework.dict.DictType;

@DictType(code = "fileStatus", label = "文件状态")
public enum FileStatus {
    @DictItem(label = "临时", color = "DEFAULT")
    TEMP,

    @DictItem(label = "使用中", color = "SUCCESS")
    IN_USE,

    @DictItem(label = "待删除", color = "ERROR")
    PENDING_DELETE
}
