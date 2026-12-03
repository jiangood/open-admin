package io.github.jiangood.openadmin.modules.job.service;

import jakarta.annotation.PostConstruct;
import jakarta.persistence.EntityManagerFactory;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Component;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.util.List;

@Slf4j
@Component
@RequiredArgsConstructor
public class JobLogStartupMigrator {
    private static final List<String> LEGACY_JOB_LOG_COLUMNS = List.of(
            "success", "fail_count", "execute_count", "total_run_time", "log_bucket", "execute_date");

    private static final List<String> LEGACY_JOB_COLUMNS = List.of("log_aggregation");

    private static final String BACKFILL_SQL = """
            update sys_job_log
               set status = case
                       when end_time is null then 'EXCEPTION'
                       when success then 'SUCCESS'
                       else 'EXCEPTION'
                   end,
                   result = case
                       when end_time is null then coalesce(result, '执行中断（应用重启）')
                       else result
                   end,
                   end_time = case
                       when end_time is null then current_timestamp
                       else end_time
                   end
             where status is null
            """;

    private final DataSource dataSource;
    private final JdbcTemplate jdbcTemplate;
    private final EntityManagerFactory entityManagerFactory;

    @PostConstruct
    void migrate() {
        try {
            if (findColumn("sys_job_log", "success") != null) {
                int count = jdbcTemplate.update(BACKFILL_SQL);
                log.info("定时任务执行记录状态回填完成，共 {} 条", count);
            }
            if (countNullStatus() > 0) {
                log.warn("仍有定时任务执行记录缺少状态，保留历史冗余列");
                return;
            }
            dropLegacyColumns("sys_job_log", LEGACY_JOB_LOG_COLUMNS);
            dropLegacyColumns("sys_job", LEGACY_JOB_COLUMNS);
        } catch (Exception e) {
            log.warn("定时任务执行记录迁移失败，保留历史冗余列: {}", e.getMessage());
        }
    }

    private long countNullStatus() {
        Long count = jdbcTemplate.queryForObject(
                "select count(*) from sys_job_log where status is null", Long.class);
        return count == null ? 0 : count;
    }

    private void dropLegacyColumns(String table, List<String> columns) {
        for (String column : columns) {
            String actual = findColumn(table, column);
            if (actual == null) {
                continue;
            }
            jdbcTemplate.execute("alter table " + table + " drop column " + actual);
            log.info("已删除历史冗余列 {}.{}", table, actual);
        }
    }

    private String findColumn(String table, String column) {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData meta = connection.getMetaData();
            try (ResultSet rs = meta.getColumns(connection.getCatalog(), null, null, null)) {
                while (rs.next()) {
                    if (table.equalsIgnoreCase(rs.getString("TABLE_NAME"))
                            && column.equalsIgnoreCase(rs.getString("COLUMN_NAME"))) {
                        return rs.getString("COLUMN_NAME");
                    }
                }
            }
        } catch (Exception e) {
            log.debug("读取表结构失败 {}.{}: {}", table, column, e.getMessage());
        }
        return null;
    }
}
