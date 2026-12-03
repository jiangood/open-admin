package io.github.jiangood.openadmin.framework.config;

import io.github.jiangood.openadmin.modules.job.entity.SysJob;
import io.github.jiangood.openadmin.modules.job.repository.SysJobRepository;
import io.github.jiangood.openadmin.modules.system.entity.Article;
import io.github.jiangood.openadmin.modules.system.entity.DataPermType;
import io.github.jiangood.openadmin.modules.system.entity.SysDictType;
import io.github.jiangood.openadmin.modules.system.entity.SysOrg;
import io.github.jiangood.openadmin.modules.system.entity.SysRole;
import io.github.jiangood.openadmin.modules.system.entity.SysUser;
import io.github.jiangood.openadmin.modules.system.enums.ArticlePosition;
import io.github.jiangood.openadmin.modules.system.repository.ArticleRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysDictTypeRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysOrgRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysRoleRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysUserRepository;
import io.github.jiangood.openadmin.util.PasswordTool;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Component;

import java.util.HashSet;
import java.util.List;
import java.util.Set;

@Slf4j
@Component
@RequiredArgsConstructor
public class SeedDataInitializer {
    private static final String LEGACY_DEFAULT_ADMIN_PASSWORD = "Open@1234";

    private static final String SEED_UNIT_ID = "1";
    private static final String SEED_DEPT_ID = "2";

    private final SysDictTypeRepository dictTypeRepository;
    private final SysOrgRepository orgRepository;
    private final SysRoleRepository roleRepository;
    private final SysUserRepository userRepository;
    private final ArticleRepository articleRepository;
    private final SysJobRepository jobRepository;

    private boolean adminCreatedThisRun;

    public void initialize() {
        adminCreatedThisRun = false;
        seedDictType();
        seedOrg();
        seedAdmin();
        seedArticles();
        seedJobs();
        log.info("框架种子数据初始化完成");
    }

    private void seedDictType() {
        if (dictTypeRepository.findById("1").isPresent()) {
            return;
        }
        SysDictType type = new SysDictType();
        type.setId("1");
        type.setTypeLabel("内置枚举");
        type.setEnabled(true);
        type.setSeq(0);
        dictTypeRepository.save(type);
    }

    private void seedOrg() {
        seedOrg(SEED_UNIT_ID, null, "默认单位", 1, 0);
        seedOrg(SEED_DEPT_ID, SEED_UNIT_ID, "默认部门", 2, 0);
    }

    private void seedOrg(String id, String pid, String name, int type, int seq) {
        if (orgRepository.existsById(id)) {
            return;
        }
        SysOrg org = new SysOrg(id);
        org.setPid(pid);
        org.setName(name);
        org.setSeq(seq);
        org.setEnabled(true);
        org.setType(type);
        orgRepository.save(org);
    }

    private void seedAdmin() {
        SysRole role = roleRepository.findById("1").orElseGet(this::createAdminRole);
        if (userRepository.existsById("1")) {
            forceLegacyDefaultAdminPasswordChange();
            return;
        }
        SysUser user = new SysUser("1");
        user.setAccount("admin");
        user.setName("管理员");
        user.setUnitId(SEED_UNIT_ID);
        user.setOrgId(SEED_DEPT_ID);
        // 初始密码随机生成并打印到启动日志，避免开源框架的固定默认密码被业务项目沿用；
        String initPassword = PasswordTool.random();
        user.setPassword(PasswordTool.encode(initPassword));
        user.setDataPermType(DataPermType.ALL);
        user.setEnabled(true);
        user.setLastPasswordChangeTime(null);
        user.setRoles(new HashSet<>(Set.of(role)));
        userRepository.save(user);
        adminCreatedThisRun = true;
        log.warn(PasswordConsoleBanner.renderPasswordBlock(
                "[INITIAL-ADMIN-PASSWORD]", "ADMIN ACCOUNT CREATED", user.getAccount(), initPassword));
    }

    public boolean isAdminCreatedThisRun() {
        return adminCreatedThisRun;
    }

    private void forceLegacyDefaultAdminPasswordChange() {
        userRepository.findById("1")
                .filter(user -> PasswordTool.getEncoder().matches(LEGACY_DEFAULT_ADMIN_PASSWORD, user.getPassword()))
                .ifPresent(user -> {
                    user.setLastPasswordChangeTime(null);
                    userRepository.save(user);
                    log.warn("[ADMIN-PASSWORD-CHECK] LEGACY DEFAULT ADMIN PASSWORD DETECTED. "
                            + "The admin account still uses the deprecated built-in password; "
                            + "a password change is required on the next login.");
                });
    }

    private SysRole createAdminRole() {
        SysRole role = new SysRole("1");
        role.setCode("admin");
        role.setName("管理员");
        role.setPerms(List.of("*"));
        role.setEnabled(true);
        role.setRemark("系统生成");
        return roleRepository.save(role);
    }

    private void seedArticles() {
        seedArticle("article_about", "about", "关于系统", "<p>欢迎使用本系统。</p>", 10);
        seedArticle("article_help", "help", "系统帮助", "<p>系统使用帮助。</p>", 20);
    }

    private void seedArticle(String id, String code, String title, String content, int seq) {
        if (articleRepository.existsById(id)) {
            return;
        }
        Article article = new Article();
        article.setId(id);
        article.setCode(code);
        article.setTitle(title);
        article.setContent(content);
        article.setPosition(ArticlePosition.HEADER_AVATAR_DROPDOWN);
        article.setSeq(seq);
        article.setEnabled(true);
        articleRepository.save(article);
    }

    private void seedJobs() {
        if (jobRepository.existsById("CleanTempFileJob")) {
            return;
        }
        SysJob job = new SysJob("CleanTempFileJob");
        job.setName("清理临时上传文件");
        job.setCron("0 0 3 * * ?");
        job.setEnabled(true);
        job.setJobClass("io.github.jiangood.openadmin.modules.system.job.CleanTempFileJob");
        jobRepository.save(job);
    }
}
