package io.github.jiangood.openadmin.util.dto;

import lombok.Data;

import java.util.List;

@Data
public class DropdownReq {
    String searchText;

    List<String> selected;
}
