package io.github.jiangood.openadmin.framework.perm;

public class PermissionActions {
    private PermissionActions() {
    }

    public static final String CREATE = "create";
    public static final String READ = "read";
    public static final String UPDATE = "update";
    public static final String DELETE = "delete";

    public static final String CREATE_OR_UPDATE = "save";

    public static final String EXPORT = "export";
    public static final String IMPORT = "import";
    public static final String UPLOAD = "upload";
    public static final String DOWNLOAD = "download";

    public static final String ENABLE = "enable";
    public static final String DISABLE = "disable";
    public static final String PUBLISH = "publish";
    public static final String UNPUBLISH = "unpublish";

    public static final String APPROVE = "approve";
    public static final String REJECT = "reject";
    public static final String AUDIT = "audit";
    public static final String CONFIRM = "confirm";
    public static final String CANCEL = "cancel";

    public static final String ASSIGN = "assign";
    public static final String REVOKE = "revoke";

    public static final String CONFIGURE = "configure";
    public static final String MANAGE = "manage";
    public static final String RESET = "reset";
    public static final String SYNC = "sync";
    public static final String BACKUP = "backup";
    public static final String RESTORE = "restore";

    public static final String PRINT = "print";
    public static final String COPY = "copy";
    public static final String MOVE = "move";
    public static final String SORT = "sort";
}
