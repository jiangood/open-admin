package io.github.jiangood.openadmin.util;

import cn.hutool.core.util.ReflectUtil;
import cn.hutool.core.text.CharSequenceUtil;
import io.github.jiangood.openadmin.util.annotation.RemarkTool;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import jakarta.persistence.RollbackException;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.ConstraintViolationException;
import lombok.extern.slf4j.Slf4j;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.transaction.TransactionSystemException;

import java.lang.reflect.Field;
import java.sql.SQLException;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Locale;
import java.util.Set;


/**
 * 将异常转换为友好的消息
 */
@Slf4j
public class ExceptionToMessageTool {
    private static final String MSG_DB_FAILED = "数据库操作失败，请检查数据或联系管理员";
    private static final String MSG_DATA_TOO_LONG = "数据长度超过限制，请修改！";

    /** MySQL：父行仍被引用 / 子行引用的父行不存在 */
    private static final int MYSQL_PARENT_ROW_ERROR = 1451;
    private static final int MYSQL_CHILD_ROW_ERROR = 1452;
    /** H2：父行仍被引用 / 子行引用的父行不存在 */
    private static final String H2_PARENT_ROW_STATE = "23503";
    private static final String H2_CHILD_ROW_STATE = "23506";

    // 兼容 MySQL 与 H2 的常见错误文案（匹配前会去掉反引号/双引号）
    private static final Pattern PATTERN_DATA_TOO_LONG_COLUMN = Pattern.compile("(?:Data|Value) too long for column '?(.*?)'?(?:\\s|:|\\(|$)", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_MISSING_DEFAULT = Pattern.compile("Field '(.*?)' doesn't have a default value", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_DUPLICATE_ENTRY = Pattern.compile("Duplicate entry '(.*?)'", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_DUPLICATE_INDEX = Pattern.compile("Unique index or primary key violation", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_NULL_COLUMN = Pattern.compile("Column '(.*?)' cannot be null", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_H2_NULL_COLUMN = Pattern.compile("NULL not allowed for column ([\\w$]+)", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_REFERENCED_TABLE = Pattern.compile("REFERENCES\\s+(?:[\\w$]+\\s*\\.\\s*)?([\\w$]+)", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_REFERENCING_TABLE_MYSQL = Pattern.compile("constraint fails\\s*\\(\\s*(?:[\\w$]+\\s*\\.\\s*)?([\\w$]+)", Pattern.CASE_INSENSITIVE);
    private static final Pattern PATTERN_REFERENCING_TABLE_H2 = Pattern.compile("constraint violation:\\s*[^:]*:\\s*(?:[\\w$]+\\s*\\.\\s*)?([\\w$]+)\\s+FOREIGN KEY", Pattern.CASE_INSENSITIVE);

    private ExceptionToMessageTool() {
    }


    public static String convert(Throwable throwable) {
        if (throwable == null) {
            return null;
        }
        String message = dispatch(throwable);

        // 中文则提示中文，非中文则使用默认提示
        if (!StringTool.hasChinese(message)) {
            message = "服务器忙";
        }
        return message;
    }

    private static String dispatch(Throwable throwable) {
        if (throwable instanceof ConstraintViolationException e) {
            return convert(e);
        }


        if (throwable instanceof DataIntegrityViolationException e) {
            return convert(e);
        }
        if (throwable instanceof TransactionSystemException e) {
            return convert(e);
        }


        return throwable.getMessage();
    }

    private static String convert(DataIntegrityViolationException e) {
        // 不同 Hibernate / Spring 版本以及驱动下包装层级不固定，沿整条 cause 链取最底层的 SQLException
        SQLException sqlEx = deepestSqlException(e);
        if (sqlEx == null || CharSequenceUtil.isBlank(sqlEx.getMessage())) {
            return MSG_DB_FAILED;
        }
        String msg = sqlEx.getMessage();

        String foreignKey = foreignKeyViolation(sqlEx, msg);
        if (foreignKey != null) {
            return foreignKey;
        }

        String duplicate = duplicateValue(msg);
        if (duplicate != null) {
            return duplicate;
        }

        String nullColumn = nullColumnName(msg);
        if (nullColumn != null) {
            return nullColumn;
        }

        String tooLong = dataTooLong(msg);
        if (tooLong != null) {
            return tooLong;
        }

        String missingDefault = missingDefaultValue(msg);
        if (missingDefault != null) {
            return missingDefault;
        }

        return MSG_DB_FAILED;
    }

    private static SQLException deepestSqlException(Throwable throwable) {
        SQLException found = null;
        Set<Throwable> visited = Collections.newSetFromMap(new IdentityHashMap<>());
        Throwable current = throwable;
        while (current != null && visited.add(current)) {
            if (current instanceof SQLException sqlEx) {
                found = sqlEx;
            }
            current = current.getCause();
        }
        return found;
    }

    private static String foreignKeyViolation(SQLException sqlEx, String rawMsg) {
        String msg = normalize(rawMsg);
        String sqlState = sqlEx.getSQLState();
        int errorCode = sqlEx.getErrorCode();

        // H2 的父子行错误文案相同，只能靠 SQLState 区分；MySQL 则可用错误码或文案区分
        boolean h2 = containsIgnoreCase(msg, "referential integrity constraint violation");
        boolean childRow = h2
                ? H2_CHILD_ROW_STATE.equals(sqlState)
                : errorCode == MYSQL_CHILD_ROW_ERROR || containsIgnoreCase(msg, "cannot add or update a child row");
        boolean parentRow = h2
                ? H2_PARENT_ROW_STATE.equals(sqlState)
                : errorCode == MYSQL_PARENT_ROW_ERROR || containsIgnoreCase(msg, "cannot delete or update a parent row");

        Pattern referencingPattern = h2 ? PATTERN_REFERENCING_TABLE_H2 : PATTERN_REFERENCING_TABLE_MYSQL;

        if (childRow) {
            String table = referencedTable(msg);
            return table != null ? "关联数据不存在（外键约束）：" + table : "关联数据不存在（外键约束）";
        }
        if (parentRow) {
            String table = capture(referencingPattern, msg);
            return table != null ? "数据仍被引用，无法删除：" + table : "数据仍被引用，无法删除";
        }
        return null;
    }

    private static String referencedTable(String msg) {
        return capture(PATTERN_REFERENCED_TABLE, msg);
    }

    private static String duplicateValue(String rawMsg) {
        String msg = normalize(rawMsg);
        Matcher m = PATTERN_DUPLICATE_ENTRY.matcher(msg);
        if (m.find() && CharSequenceUtil.isNotBlank(m.group(1))) {
            return "操作失败，数据重复：" + m.group(1);
        }
        if (PATTERN_DUPLICATE_INDEX.matcher(msg).find()) {
            return "操作失败，数据重复";
        }
        return null;
    }

    private static String nullColumnName(String rawMsg) {
        String msg = normalize(rawMsg);
        String column = capture(PATTERN_NULL_COLUMN, msg);
        if (column == null) {
            column = capture(PATTERN_H2_NULL_COLUMN, msg);
        }
        return column != null ? "字段" + column + "不能为空" : null;
    }

    private static String dataTooLong(String rawMsg) {
        String msg = normalize(rawMsg);
        if (!containsIgnoreCase(msg, "data too long") && !containsIgnoreCase(msg, "value too long")) {
            return null;
        }
        String column = capture(PATTERN_DATA_TOO_LONG_COLUMN, msg);
        return column != null ? "字段" + column + "长度超过限制，请修改！" : MSG_DATA_TOO_LONG;
    }

    private static String missingDefaultValue(String rawMsg) {
        String column = capture(PATTERN_MISSING_DEFAULT, normalize(rawMsg));
        return column != null ? "字段" + column + "缺少默认值（表结构与实体可能不一致）" : null;
    }

    private static String capture(Pattern pattern, String msg) {
        Matcher m = pattern.matcher(msg);
        if (m.find() && CharSequenceUtil.isNotBlank(m.group(1))) {
            return m.group(1);
        }
        return null;
    }

    private static String normalize(String msg) {
        return msg.replace("`", "").replace("\"", "");
    }

    private static boolean containsIgnoreCase(String msg, String keyword) {
        return msg.toLowerCase(Locale.ROOT).contains(keyword.toLowerCase(Locale.ROOT));
    }

    private static String convert(ConstraintViolationException e) {
        Set<ConstraintViolation<?>> constraintViolations = e.getConstraintViolations();
        StringBuilder sb = new StringBuilder();

        for (ConstraintViolation<?> v : constraintViolations) {
            String fieldName = v.getPropertyPath().toString();
            String message = v.getMessage();

            Class<?> cls = v.getRootBeanClass();

            Field field = ReflectUtil.getField(cls, fieldName);
            String fieldCnName = RemarkTool.getRemark(field);
            if (fieldCnName != null) {
                fieldName = fieldCnName;
            }

            sb.append("【").append(fieldName).append("】错误：");
            sb.append(message);
            sb.append(" \r\n");
        }

        return sb.toString();
    }


    private static String convert(TransactionSystemException e) {
        if (e.getCause() != null) {
            RollbackException cause = (RollbackException) e.getCause();
            if (cause != null) {
                Throwable cause2 = cause.getCause();
                if (cause2 instanceof ConstraintViolationException cve) {
                    return convert(cve);
                }
            }
        }
        return "服务器忙";
    }
}


