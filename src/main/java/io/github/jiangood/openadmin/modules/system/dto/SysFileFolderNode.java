package io.github.jiangood.openadmin.modules.system.dto;

import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.ArrayList;
import java.util.List;

@Data
@NoArgsConstructor
public class SysFileFolderNode {
    private String key;

    private String title;

    private int count;

    private List<SysFileFolderNode> children = new ArrayList<>();

    public SysFileFolderNode(String key, String title) {
        this.key = key;
        this.title = title;
    }
}
