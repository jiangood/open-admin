package io.github.jiangood.openadmin.modules.logviewer.controller;

import io.github.jiangood.openadmin.modules.logviewer.dto.LogChunk;
import io.github.jiangood.openadmin.modules.logviewer.perm.LogKeyPermissionRegistry;
import io.github.jiangood.openadmin.modules.logviewer.service.FileLogService;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import jakarta.annotation.Resource;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.io.IOException;
import java.io.PrintWriter;

@RestController
@RequestMapping("admin/sys/log")
public class SysFileLogController {
    @Resource
    private FileLogService fileLogService;

    @Resource
    private LogKeyPermissionRegistry logKeyPermissionRegistry;

    @Deprecated(since = "3.3.1", forRemoval = false)
    @GetMapping("{*key}")
    public AjaxResult log(@PathVariable String key,
                          @RequestParam(defaultValue = "0") long offset,
                          @RequestParam(defaultValue = "0") int length) throws IOException {
        logKeyPermissionRegistry.checkPermission(key);
        LogChunk chunk = fileLogService.readChunk(key, offset, length);
        return AjaxResult.ok().data(chunk);
    }

    @GetMapping("raw/{*key}")
    public void raw(@PathVariable String key, HttpServletResponse response) throws IOException {
        logKeyPermissionRegistry.checkPermission(key);

        response.setCharacterEncoding("utf-8");
        response.setContentType("text/plain; charset=utf-8");

        PrintWriter out = response.getWriter();
        out.print(fileLogService.readLogContent(key));
    }

    @GetMapping({"raw", "raw/"})
    public AjaxResult rawWithoutKey() {
        return AjaxResult.err(400, "缺少日志文件 key");
    }
}
