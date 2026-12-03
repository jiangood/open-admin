package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.transaction.TransactionSystemException;
import java.sql.SQLException;
import java.sql.SQLIntegrityConstraintViolationException;
import static org.junit.jupiter.api.Assertions.*;

class ExceptionToMessageToolTest {
    @Test
    void testConvertWithNull() {
        String message = ExceptionToMessageTool.convert(null);
        assertNull(message);
    }

    @Test
    void testConvertWithGeneralException() {
        Exception exception = new Exception("Internal server error");
        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("服务器忙", message);
    }

    @Test
    void testConvertWithChineseException() {
        Exception exception = new Exception("测试异常消息");
        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("测试异常消息", message);
    }

    @Test
    void testConvertWithDataIntegrityViolationException() {
        SQLIntegrityConstraintViolationException sqlException = new SQLIntegrityConstraintViolationException("Data too long for column 'name'");
        Exception causeException = new Exception(sqlException);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", causeException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("字段name长度超过限制，请修改！", message);
    }

    @Test
    void testConvertWithDuplicateDataException() {
        SQLIntegrityConstraintViolationException sqlException = new SQLIntegrityConstraintViolationException("Duplicate entry 'test' for key 'name'");
        Exception causeException = new Exception(sqlException);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", causeException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertTrue(message.contains("重复"));
    }

    @Test
    void testConvertWithNullColumnException() {
        SQLIntegrityConstraintViolationException sqlException = new SQLIntegrityConstraintViolationException("Column 'name' cannot be null");
        Exception causeException = new Exception(sqlException);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", causeException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("字段name不能为空", message);
    }

    @Test
    void testConvertWithGenericDataIntegrityViolationException() {
        // 测试一般数据完整性异常（无根因），兜底文案保持中性
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation");

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("数据库操作失败，请检查数据或联系管理员", message);
    }

    @Test
    void testConvertWithUnknownSqlException() {
        SQLException sqlException = new SQLException("Unknown database error", "HY000", 1105);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("数据库操作失败，请检查数据或联系管理员", message);
    }

    @Test
    void testConvertWithMysql1364MissingDefaultValue() {
        SQLException sqlException = new SQLException("Field 'enabled' doesn't have a default value", "HY000", 1364);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("字段enabled缺少默认值（表结构与实体可能不一致）", message);
    }

    @Test
    void testConvertWithMultiLayerCauseWrapping() {
        SQLException sqlException = new SQLException("Field 'enabled' doesn't have a default value", "HY000", 1364);
        RuntimeException layer2 = new RuntimeException("could not execute statement", sqlException);
        Exception layer1 = new Exception("nested exception", layer2);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", layer1);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("字段enabled缺少默认值（表结构与实体可能不一致）", message);
    }

    @Test
    void testConvertWithForeignKeyChildRow() {
        SQLException sqlException = new SQLException(
                "Cannot add or update a child row: a foreign key constraint fails "
                        + "(`demo`.`t_order`, CONSTRAINT `fk_order_user` FOREIGN KEY (`user_id`) REFERENCES `t_user` (`id`))",
                "23000", 1452);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("关联数据不存在（外键约束）：t_user", message);
    }

    @Test
    void testConvertWithForeignKeyParentRow() {
        SQLException sqlException = new SQLException(
                "Cannot delete or update a parent row: a foreign key constraint fails "
                        + "(`demo`.`t_order`, CONSTRAINT `fk_order_user` FOREIGN KEY (`user_id`) REFERENCES `t_user` (`id`))",
                "23000", 1451);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("数据仍被引用，无法删除：t_order", message);
    }

    @Test
    void testConvertWithH2DuplicateKey() {
        SQLException sqlException = new SQLException(
                "Unique index or primary key violation: \"PUBLIC.CONSTRAINT_4 PRIMARY KEY ON PUBLIC.T_PARENT(ID) "
                        + "( /* key:1 */ 1, 'abc')\"; SQL statement:\nINSERT INTO t_parent (id, name) VALUES (1, 'x') [23505-252]",
                "23505", 23505);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertTrue(message.contains("重复"));
    }

    @Test
    void testConvertWithH2NullColumn() {
        SQLException sqlException = new SQLException(
                "NULL not allowed for column \"ENABLED\"; SQL statement:\nINSERT INTO t_notnull (id) VALUES (1) [23502-252]",
                "23502", 23502);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("字段ENABLED不能为空", message);
    }

    @Test
    void testConvertWithH2ValueTooLong() {
        SQLException sqlException = new SQLException(
                "Value too long for column \"NAME CHARACTER VARYING(3)\": \"'abcd' (4)\"; SQL statement:\n"
                        + "INSERT INTO t_parent (id, name) VALUES (2, 'abcd') [22001-252]",
                "22001", 22001);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("字段NAME长度超过限制，请修改！", message);
    }

    @Test
    void testConvertWithH2ForeignKeyChildRow() {
        SQLException sqlException = new SQLException(
                "Referential integrity constraint violation: \"FK_CHILD_PARENT: PUBLIC.T_CHILD FOREIGN KEY(PARENT_ID) "
                        + "REFERENCES PUBLIC.T_PARENT(ID) (999)\"; SQL statement:\n"
                        + "INSERT INTO t_child (id, parent_id) VALUES (1, 999) [23506-252]",
                "23506", 23506);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("关联数据不存在（外键约束）：T_PARENT", message);
    }

    @Test
    void testConvertWithH2ForeignKeyParentRow() {
        SQLException sqlException = new SQLException(
                "Referential integrity constraint violation: \"FK_CHILD_PARENT: PUBLIC.T_CHILD FOREIGN KEY(PARENT_ID) "
                        + "REFERENCES PUBLIC.T_PARENT(ID) (1)\"; SQL statement:\n"
                        + "DELETE FROM t_parent WHERE id = 1 [23503-252]",
                "23503", 23503);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("数据仍被引用，无法删除：T_CHILD", message);
    }

    @Test
    void testConvertWithDataTooLongWithoutColumnName() {
        // 无法解析字段名时保留原兜底文案
        SQLException sqlException = new SQLException("Data too long", "22001", 1406);
        DataIntegrityViolationException exception = new DataIntegrityViolationException("Data integrity violation", sqlException);

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("数据长度超过限制，请修改！", message);
    }

    @Test
    void testConvertWithTransactionSystemException() {
        // 测试事务系统异常 - 不包含ConstraintViolationException
        TransactionSystemException exception = new TransactionSystemException("Transaction system exception");

        String message = ExceptionToMessageTool.convert(exception);
        assertNotNull(message);
        assertEquals("服务器忙", message);
    }
}
