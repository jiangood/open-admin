from open_admin import JobContext, JobResult, register_job


@register_job(label="业务示例任务", key="biz-demo:noop")
class BizDemoNoopJob:
    def execute(self, ctx: JobContext) -> JobResult:
        ctx.logger.info("业务示例任务执行完成")
        return JobResult.ok("业务示例任务执行完成")
