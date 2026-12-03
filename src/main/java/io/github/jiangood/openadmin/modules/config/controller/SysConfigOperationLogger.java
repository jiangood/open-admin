package io.github.jiangood.openadmin.modules.config.controller;

import io.github.jiangood.openadmin.framework.log.Log;
import io.github.jiangood.openadmin.framework.log.OperationLogContext;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import org.springframework.stereotype.Component;
import org.springframework.web.bind.annotation.RequestBody;

import java.util.List;

@Component
public class SysConfigOperationLogger {
    @Log("系统参数-修改")
    public AjaxResult updated(@RequestBody List<String> keys) {
        OperationLogContext.setDetail("修改参数：" + joinKeys(keys));
        return AjaxResult.ok().data(keys);
    }

    @Log("系统参数-恢复默认")
    public AjaxResult reset(@RequestBody List<String> keys) {
        OperationLogContext.setDetail("恢复默认参数：" + joinKeys(keys));
        return AjaxResult.ok().data(keys);
    }

    private static String joinKeys(List<String> keys) {
        return keys == null || keys.isEmpty() ? "（无）" : String.join("、", keys);
    }
}
