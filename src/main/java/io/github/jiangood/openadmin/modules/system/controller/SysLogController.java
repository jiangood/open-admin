package io.github.jiangood.openadmin.modules.system.controller;


import io.github.jiangood.openadmin.framework.data.specification.Spec;
import io.github.jiangood.openadmin.framework.perm.HasPermission;
import io.github.jiangood.openadmin.modules.system.entity.SysLog;
import io.github.jiangood.openadmin.modules.system.service.SysLogService;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;


@RestController
@RequestMapping("admin/sys-log")
@RequiredArgsConstructor
public class SysLogController {


    private final SysLogService service;


    @HasPermission("sys-log:read")
    @GetMapping("page")
    public AjaxResult page(String dateRange, String operation, String detail, String username, String userId, String ip,
                           String fingerprint,
                           @PageableDefault(sort = "operationTime", direction = Sort.Direction.DESC) Pageable pageable) {
        Spec<SysLog> q = Spec.of();
        q.betweenDateRange(SysLog.Fields.operationTime, dateRange, true);
        q.like(SysLog.Fields.operation, operation);
        q.like(SysLog.Fields.detail, detail);
        q.like(SysLog.Fields.username, username);
        q.eq(SysLog.Fields.userId, userId);
        q.eq(SysLog.Fields.ip, ip);
        if (StringUtils.hasText(fingerprint)) {
            q.eq(SysLog.Fields.fingerprint, fingerprint.trim());
        }

        Page<SysLog> page = service.findAll(q, pageable);
        return AjaxResult.ok().data(page);
    }


}
