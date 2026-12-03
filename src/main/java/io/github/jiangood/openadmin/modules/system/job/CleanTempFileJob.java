package io.github.jiangood.openadmin.modules.system.job;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.data.JdbcRunner;
import io.github.jiangood.openadmin.framework.enums.FileStatus;
import io.github.jiangood.openadmin.modules.job.BaseJob;
import io.github.jiangood.openadmin.modules.job.JobDescription;
import io.github.jiangood.openadmin.modules.job.JobResult;
import io.github.jiangood.openadmin.modules.system.entity.SysFile;
import io.github.jiangood.openadmin.modules.system.repository.SysFileRepository;
import io.github.jiangood.openadmin.modules.system.service.SysFileService;
import jakarta.annotation.Resource;
import org.quartz.DisallowConcurrentExecution;
import org.quartz.JobDataMap;
import org.slf4j.Logger;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Component;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.List;

@Component
@DisallowConcurrentExecution
@JobDescription(label = "清理临时上传文件", params = {})
public class CleanTempFileJob extends BaseJob {
    private static final int PAGE_SIZE = 1000;

    @Resource
    private SysFileRepository sysFileRepository;
    @Resource
    private SysFileService sysFileService;
    @Resource
    private JdbcRunner jdbcRunner;
    @Resource
    private SystemProperties systemProperties;

    @Override
    public JobResult execute(JobDataMap data, Logger logger) throws Exception {
        int cleanMinutes = systemProperties.getFile().getCleanTempMinutes();
        LocalDateTime deadline = LocalDateTime.now(ZoneId.systemDefault()).minusMinutes(cleanMinutes);

        Stats stats = new Stats();

        // 1. 标记超时临时文件为待删除（TEMP -> PENDING_DELETE）
        stats.tempCount = sysFileRepository.updateStatusByStatusAndCreateTimeBefore(
                FileStatus.TEMP, FileStatus.PENDING_DELETE, deadline);

        markOrphans(logger, stats);

        deletePendingFiles(stats);

        String summary = "清理完成，标记临时 " + stats.tempCount + " 个，标记孤儿 " + stats.orphanCount
                + " 个，删除待删 " + stats.deletedCount + " 个，失败 " + stats.failureCount + " 个";
        logger.info(summary);
        return stats.failureCount > 0 ? JobResult.partial(summary) : JobResult.ok(summary);
    }

    private void markOrphans(Logger logger, Stats stats) {
        for (SysFile file : sysFileRepository.findByStatus(FileStatus.IN_USE)) {
            try {
                if (!jdbcRunner.existsById(file.getJoinTable(), file.getJoinId())) {
                    sysFileRepository.updateStatusByObjectNames(List.of(file.getObjectName()), FileStatus.PENDING_DELETE);
                    stats.orphanCount++;
                }
            } catch (Exception e) {
                stats.failureCount++;
                logger.error("检查业务记录存在性失败: joinTable={}, joinId={}, error={}",
                        file.getJoinTable(), file.getJoinId(), e.getMessage());
            }
        }
    }

    private void deletePendingFiles(Stats stats) {
        while (true) {
            List<SysFile> content = sysFileRepository.findByStatus(FileStatus.PENDING_DELETE, PageRequest.of(0, PAGE_SIZE)).getContent();
            if (content.isEmpty()) {
                break;
            }
            int deletedRound = 0;
            for (SysFile file : content) {
                if (sysFileService.deleteFileInternal(file)) {
                    stats.deletedCount++;
                    deletedRound++;
                }
            }
            if (deletedRound == 0) {
                stats.failureCount += content.size();
                break;
            }
        }
    }

    private static class Stats {
        int tempCount;
        int orphanCount;
        int deletedCount;
        int failureCount;
    }
}
