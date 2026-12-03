package io.github.jiangood.openadmin.modules.job.dto;

import lombok.Data;

@Data
public class LogSizeStat {
    private long bytes;

    private long files;

    private Long warnMb;

    private Boolean warn;
}
