package io.github.jiangood.openadmin.modules.job.quartz;

import io.github.jiangood.openadmin.modules.job.entity.SysJob;
import jakarta.annotation.Resource;
import lombok.extern.slf4j.Slf4j;
import org.quartz.*;
import org.springframework.stereotype.Component;

import java.util.Map;

@Slf4j
@Component
public class QuartzManager {
    @Resource
    private Scheduler scheduler;

    @SuppressWarnings("unchecked")
    private static JobDetail getJobDetail(SysJob job) throws ClassNotFoundException {
        String jobClass = job.getJobClass();
        Class<? extends Job> cls = (Class<? extends Job>) Class.forName(jobClass);

        Map<String, Object> jobDataMap = job.getJobDataMap();

        return JobBuilder.newJob(cls)
                .withIdentity(job.getName())
                .usingJobData(new JobDataMap(jobDataMap))
                .build();
    }

    public void deleteJob(SysJob job) throws SchedulerException {
        deleteJobByName(job.getName());
    }

    public void deleteJobByName(String name) throws SchedulerException {
        if (name == null) {
            return;
        }
        JobKey jobKey = JobKey.jobKey(name);
        if (scheduler.checkExists(jobKey)) {
            scheduler.deleteJob(jobKey);
        }
    }

    public void scheduleJob(SysJob job) throws SchedulerException, ClassNotFoundException {
        JobDetail jobDetail = getJobDetail(job);

        CronScheduleBuilder scheduleBuilder = CronScheduleBuilder.cronSchedule(job.getCron())
                .withMisfireHandlingInstructionFireAndProceed();

        Trigger trigger = TriggerBuilder.newTrigger()
                .withIdentity(job.getName())
                .withSchedule(scheduleBuilder)
                .build();

        scheduler.scheduleJob(jobDetail, trigger);
    }

    public void triggerJob(SysJob job) throws SchedulerException, ClassNotFoundException {
        if (Boolean.TRUE.equals(job.getEnabled())) {
            JobKey jobKey = JobKey.jobKey(job.getName());
            scheduler.triggerJob(jobKey);
        } else {
            deleteJob(job);
            log.info("由于job已禁用，创建一个临时job，只执行一次");
            JobDetail jobDetail = getJobDetail(job);

            Trigger trigger = TriggerBuilder.newTrigger()
                    .withIdentity(job.getName())
                    .startNow()
                    .withSchedule(SimpleScheduleBuilder.simpleSchedule()
                            .withRepeatCount(0))
                    .build();

            scheduler.scheduleJob(jobDetail, trigger);
        }
    }

    public boolean interruptJob(SysJob job) throws SchedulerException {
        if (job == null || job.getName() == null) {
            return false;
        }
        JobKey jobKey = JobKey.jobKey(job.getName());
        if (!scheduler.checkExists(jobKey)) {
            return false;
        }
        return scheduler.interrupt(jobKey);
    }
}
