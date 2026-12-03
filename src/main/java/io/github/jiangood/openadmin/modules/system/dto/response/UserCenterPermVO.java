package io.github.jiangood.openadmin.modules.system.dto.response;

import lombok.Data;

import java.util.List;

@Data
public class UserCenterPermVO {
    private String dataPermLabel;

    private List<OrgRow> orgRows;

    private List<MenuRow> menuRows;

    @Data
    public static class OrgRow {
        private String key;
        private String title;
        private String status;
        private List<OrgRow> children;
    }

    @Data
    public static class MenuRow {
        private String key;
        private String title;
        private List<String> perms;
        private String status;
        private List<MenuRow> children;
    }
}
