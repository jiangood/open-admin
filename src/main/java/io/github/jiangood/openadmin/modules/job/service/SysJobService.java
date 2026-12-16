package io.github.jiangood.openadmin.modules.job.service;

import io.github.jiangood.openadmin.framework.data.BaseService;
import io.github.jiangood.openadmin.framework.data.specification.Spec;
import io.github.jiangood.openadmin.modules.job.entity.SysJob;
import io.github.jiangood.openadmin.modules.job.entity.SysJobLog;
import io.github.jiangood.openadmin.modules.job.quartz.QuartzManager;
import io.github.jiangood.openadmin.modules.job.repository.SysJobLogRepository;
import io.github.jiangood.openadmin.modules.logviewer.service.FileLogService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.quartz.CronExpression;
import org.quartz.Job;
import org.quartz.SchedulerException;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.Assert;

import java.util.List;

@Slf4j
@RequiredArgsConstructor
@Service
public class SysJobService extends BaseService<SysJob> {
    private final QuartzManager quartzService;
    private final SysJobLogRepository sysJobLogRepository;
    private final FileLogService fileLogService;
    private final JobLogSizeService jobLogSizeService;

    @Transactional(rollbackFor = Exception.class)
    public SysJob saveJob(SysJob input) throws Exception {
        SysJob db;
        String oldName = null;
        if (input.isNew()) {
            db = repository.save(input);
        } else {
            SysJob old = repository.findById(input.getId()).orElse(null);
            Assert.notNull(old, "任务不存在");
            oldName = old.getName();
            old.setName(input.getName());
            old.setCron(input.getCron());
            old.setEnabled(input.getEnabled());
            old.setJobClass(input.getJobClass());
            old.setJobData(input.getJobData());
            old.setExtraInfo(input.getExtraInfo());
            db = old;
        }

        // 先校验调度参数，确保后续 Quartz 操作不会因参数错误失败：
        // 否则若先删除旧任务后 scheduleJob 抛出异常，数据库回滚但旧任务在 Quartz 中已丢失
        if (db.getEnabled()) {
            validateSchedulable(db);
        }

        // 改名场景：先按变更前的旧 name 清理 Quartz 任务/触发器，避免残留任务继续触发
        quartzService.deleteJobByName(oldName);
        quartzService.deleteJob(db);
        if (db.getEnabled()) {
            quartzService.scheduleJob(db);
        }

        return null;
    }

    private void validateSchedulable(SysJob job) {
        if (job.getCron() == null || !CronExpression.isValidExpression(job.getCron())) {
            throw new IllegalArgumentException("cron 表达式不合法: " + job.getCron());
        }
        Class<?> cls;
        try {
            cls = Class.forName(job.getJobClass());
        } catch (ClassNotFoundException e) {
            throw new IllegalArgumentException("任务执行类不存在: " + job.getJobClass());
        }
        if (!Job.class.isAssignableFrom(cls)) {
            throw new IllegalArgumentException("任务执行类未实现 Job 接口: " + job.getJobClass());
        }
    }

    @Transactional(rollbackFor = Exception.class)
    public void deleteJob(String id) throws SchedulerException {
        log.info("删除定时任务 {}", id);
        SysJob job = repository.findById(id).orElse(null);
        Assert.notNull(job, "该任务已被删除，请勿重复操作");
        quartzService.deleteJob(job);

        List<SysJobLog> logs = sysJobLogRepository.findBySysJobId(id);
        sysJobLogRepository.deleteAll(logs);
        for (SysJobLog jobLog : logs) {
            try {
                fileLogService.deleteLog("job/" + jobLog.getId());
            } catch (Exception e) {
                log.warn("删除任务日志文件失败: logId={}, {}", jobLog.getId(), e.getMessage());
            }
        }

        jobLogSizeService.invalidate();
        deleteById(id);
    }

    public Page<SysJobLog> findAllExecuteRecord(Specification<SysJobLog> q, Pageable pageable) {
        return sysJobLogRepository.findAll(q, pageable);
    }

    public Page<SysJob> page(String searchText, Pageable pageable) throws SchedulerException {
        Spec<SysJob> spec = Spec.of();
        spec.orLike(searchText, SysJob.Fields.name, SysJob.Fields.jobClass, SysJob.Fields.jobKey);
        return repository.findAll(spec, pageable);
    }
}
