package io.github.jiangood.openadmin.framework.data;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

import java.util.List;
import java.util.Map;

public interface JdbcRunner {
    <T> T findById(String table, Object id, Class<T> cls);

    Map<String, Object> findById(String table, Object id);

    <T> T findOne(Class<T> cls, String sql, Object... params);

    Map<String, Object> findOne(String sql, Object... params);

    <T> List<T> findAll(String table, Class<T> cls);

    <T> List<T> findAll(Class<T> cls, String sql, Object... params);

    List<Map<String, Object>> findAll(String sql, Object... params);

    // Oracle 12c+ / SQL Server 2012+ 用 offset fetch（SQL 无 order by 且未指定 Sort 时按首列排序兜底）。

    <T> Page<T> findAll(String table, Pageable pageable, Class<T> cls);

    <T> Page<T> findAll(Class<T> cls, Pageable pageable, String sql, Object... params);

    Page<Map<String, Object>> findAll(Pageable pageable, String sql, Object... params);

    long count(String table);

    Long findLong(String sql, Object... params);

    boolean existsById(String table, Object id);

    int save(String table, Map<String, Object> data);

    int deleteById(String table, Object id);

    int update(String sql, Object... params);
}
