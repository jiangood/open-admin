from open_admin import ConfigGroupDef, ConfigSpec, register_config_group


def register_business_config() -> None:
    register_config_group(
        ConfigGroupDef(
            code="biz-demo",
            label="业务示例",
            description="业务项目通过公开 API 注册的系统参数分组",
            seq=100,
            items=[
                ConfigSpec(
                    key="biz.demo.greeting",
                    label="列表提示语",
                    type="string",
                    default="欢迎使用业务示例",
                    public=True,
                    hint="会出现在 /api/public/site-info 的 config 中",
                ),
                ConfigSpec(
                    key="biz.demo.max-rows",
                    label="单页上限",
                    type="int",
                    default=100,
                    min=1,
                    max=1000,
                ),
            ],
        ),
        replace=True,
    )
