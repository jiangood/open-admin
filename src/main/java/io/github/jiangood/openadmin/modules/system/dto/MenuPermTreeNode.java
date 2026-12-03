package io.github.jiangood.openadmin.modules.system.dto;

import com.fasterxml.jackson.annotation.JsonInclude;
import lombok.Data;

import java.util.List;

@Data
@JsonInclude(JsonInclude.Include.NON_NULL)
public class MenuPermTreeNode {
    private String id;

    private String pid;

    private String name;

    private List<String> permCodes;

    private List<String> permNames;

    private List<MenuPermTreeNode> children;
}
