package io.github.jiangood.openadmin.modules.job.dto.request;

import lombok.Data;

import java.util.List;

@Data
public class JobImportReq {
    List<String> keys;
}
