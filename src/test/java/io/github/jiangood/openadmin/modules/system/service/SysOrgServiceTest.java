package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.modules.system.dto.request.OrgReq;
import io.github.jiangood.openadmin.modules.system.entity.SysOrg;
import io.github.jiangood.openadmin.modules.system.repository.SysOrgRepository;
import io.github.jiangood.openadmin.util.BeanTool;
import io.github.jiangood.openadmin.util.JsonTool;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.annotation.Transactional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
@Transactional
class SysOrgServiceTest {
    @Autowired
    private SysOrgRepository sysOrgRepository;

    @Autowired
    private SysOrgService sysOrgService;

    @Test
    void update_shouldUpdateInPlaceInsteadOfCreatingNewOrg() throws Exception {
        SysOrg org = new SysOrg();
        org.setName("默认单位");
        org.setEnabled(true);
        org.setType(1);
        sysOrgRepository.save(org);
        long countBefore = sysOrgRepository.count();

        String body = "{\"id\":\"" + org.getId()
                + "\",\"name\":\"默认单位-改名\",\"enabled\":true,\"type\":1}";
        OrgReq req = JsonTool.jsonToBean(body, OrgReq.class);
        SysOrg input = BeanTool.copy(req, new SysOrg());
        input.setType(req.getType());

        sysOrgService.save(input);

        assertEquals(countBefore, sysOrgRepository.count(), "更新不应该新增机构");
        SysOrg db = sysOrgRepository.findById(org.getId()).orElse(null);
        assertEquals("默认单位-改名", db.getName());
        assertEquals(org.getId(), db.getId());
    }

    @Test
    void save_whenParentNotFound_shouldThrow() {
        SysOrg created = new SysOrg();
        created.setName("孤儿机构");
        created.setEnabled(true);
        created.setType(2);
        created.setPid("missing-parent");
        IllegalStateException createEx = assertThrows(IllegalStateException.class,
                () -> sysOrgService.save(created));
        assertEquals("父机构不存在", createEx.getMessage());

        SysOrg org = new SysOrg();
        org.setName("待更新机构");
        org.setEnabled(true);
        org.setType(2);
        sysOrgRepository.save(org);
        SysOrg update = new SysOrg();
        update.setId(org.getId());
        update.setName("待更新机构-改");
        update.setEnabled(true);
        update.setType(2);
        update.setPid("missing-parent");
        IllegalStateException updateEx = assertThrows(IllegalStateException.class,
                () -> sysOrgService.save(update));
        assertEquals("父机构不存在", updateEx.getMessage());
    }
}
