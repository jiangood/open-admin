package io.github.jiangood.openadmin.modules.logviewer.dto;

import lombok.Getter;
import lombok.Setter;

@Deprecated(since = "3.3.1", forRemoval = false)
@Getter
@Setter
public class LogChunk {
    private String content = "";

    private long nextOffset;

    private boolean eof;
}
