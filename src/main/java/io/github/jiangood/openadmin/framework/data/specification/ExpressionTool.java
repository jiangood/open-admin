package io.github.jiangood.openadmin.framework.data.specification;

import jakarta.persistence.criteria.*;

public class ExpressionTool {
    private ExpressionTool() {
    }

    public static Expression<?> getPath(Root<?> root, String field) {
        if (!field.contains(".")) {
            return root.get(field);
        }

        String[] parts = field.split("\\.");
        Path<?> path = root;

        for (int i = 0; i < parts.length - 1; i++) {
            String joinProperty = parts[i];

            // 如果当前路径是 Root，则执行 Join。使用 LEFT JOIN 避免过滤掉关联为 null 的记录。
            if (path instanceof Root) {
                path = ((Root<?>) path).join(joinProperty, JoinType.LEFT);
            } else if (path instanceof Join) {
                path = ((Join<?, ?>) path).join(joinProperty, JoinType.LEFT);
            } else {
                path = path.get(joinProperty);
            }
        }

        return path.get(parts[parts.length - 1]);
    }
}
