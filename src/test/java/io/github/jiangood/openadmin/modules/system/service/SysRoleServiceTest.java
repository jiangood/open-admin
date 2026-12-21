package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.framework.config.MenuDefinition;
import io.github.jiangood.openadmin.modules.system.entity.SysRole;
import io.github.jiangood.openadmin.modules.system.repository.SysMenuRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysRoleRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysUserRepository;
import io.github.jiangood.openadmin.util.BusinessException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Optional;
import java.util.Set;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SysRoleServiceTest {
    @Mock
    private SysRoleRepository roleRepository;

    @Mock
    private SysMenuRepository sysMenuRepository;

    @Mock
    private SysUserRepository sysUserRepository;

    private SysRoleService sysRoleService;

    @BeforeEach
    void setUp() {
        sysRoleService = new SysRoleService(roleRepository, sysMenuRepository, sysUserRepository);
        ReflectionTestUtils.setField(sysRoleService, "repository", roleRepository);
    }

    @Test
    void testOwnMenu_whenRoleIsAdmin_shouldReturnAllMenus() {
        SysRole adminRole = new SysRole();
        adminRole.setId("1");
        adminRole.setCode("admin");
        MenuDefinition menu1 = new MenuDefinition();
        menu1.setId("sys");
        menu1.setName("系统管理");
        menu1.setSeq(1);

        MenuDefinition menu2 = new MenuDefinition();
        menu2.setId("sys-user");
        menu2.setName("用户管理");
        menu2.setPid("sys");
        menu2.setSeq(2);

        List<MenuDefinition> allMenus = Arrays.asList(menu1, menu2);

        when(roleRepository.findById("1")).thenReturn(Optional.of(adminRole));
        when(sysMenuRepository.findAll()).thenReturn(allMenus);

        List<MenuDefinition> result = sysRoleService.ownMenu("1");

        assertNotNull(result);
        assertEquals(2, result.size());
        verify(sysMenuRepository, times(1)).findAll();
        verify(sysMenuRepository, never()).findAllById(any());
    }

    @Test
    void testOwnMenu_whenRoleIsNotAdmin_shouldReturnRoleMenus() {
        SysRole normalRole = new SysRole();
        normalRole.setId("2");
        normalRole.setCode("normal");
        normalRole.setMenus(Arrays.asList("sys", "sys-user"));

        MenuDefinition menu1 = new MenuDefinition();
        menu1.setId("sys");
        menu1.setName("系统管理");
        menu1.setSeq(1);

        MenuDefinition menu2 = new MenuDefinition();
        menu2.setId("sys-user");
        menu2.setName("用户管理");
        menu2.setPid("sys");
        menu2.setSeq(2);

        MenuDefinition menu3 = new MenuDefinition();
        menu3.setId("sys-role");
        menu3.setName("角色管理");
        menu3.setPid("sys");
        menu3.setSeq(3);

        when(roleRepository.findById("2")).thenReturn(Optional.of(normalRole));
        when(sysMenuRepository.findAllById(Arrays.asList("sys", "sys-user"))).thenReturn(
            Arrays.asList(menu1, menu2)
        );

        List<MenuDefinition> result = sysRoleService.ownMenu("2");

        assertNotNull(result);
        assertEquals(2, result.size());
        verify(sysMenuRepository, never()).findAll();
        verify(sysMenuRepository, times(1)).findAllById(Arrays.asList("sys", "sys-user"));
    }

    @Test
    void testOwnMenu_whenRoleHasNoMenus_shouldReturnEmptyList() {
        SysRole normalRole = new SysRole();
        normalRole.setId("3");
        normalRole.setCode("emptymenu");
        normalRole.setMenus(Arrays.asList());

        when(roleRepository.findById("3")).thenReturn(Optional.of(normalRole));

        List<MenuDefinition> result = sysRoleService.ownMenu("3");

        assertNotNull(result);
        assertTrue(result.isEmpty());
    }

    @Test
    void testOwnMenu_whenRoleMenusIsNull_shouldReturnEmptyList() {
        SysRole normalRole = new SysRole();
        normalRole.setId("4");
        normalRole.setCode("normal");

        when(roleRepository.findById("4")).thenReturn(Optional.of(normalRole));

        List<MenuDefinition> result = sysRoleService.ownMenu("4");

        assertNotNull(result);
        assertTrue(result.isEmpty());
        verify(sysMenuRepository, never()).findAllById(any());
    }

    @Test
    void testOwnMenu_withMultipleRoles() {
        SysRole role1 = new SysRole();
        role1.setId("1");
        role1.setCode("admin");
        role1.setEnabled(true);
        SysRole role2 = new SysRole();
        role2.setId("2");
        role2.setCode("normal");
        role2.setEnabled(true);
        role2.setMenus(Arrays.asList("sys"));

        MenuDefinition menu1 = new MenuDefinition();
        menu1.setId("sys");
        menu1.setName("系统管理");

        when(roleRepository.findById("1")).thenReturn(Optional.of(role1));
        when(roleRepository.findById("2")).thenReturn(Optional.of(role2));
        when(sysMenuRepository.findAll()).thenReturn(Arrays.asList(menu1));

        Set<SysRole> roles = new HashSet<>(Arrays.asList(role1, role2));
        List<MenuDefinition> result = sysRoleService.ownMenu(roles);

        assertNotNull(result);
        assertFalse(result.isEmpty());
    }

    @Test
    void testFindByCode_whenExists() {
        SysRole role = new SysRole();
        role.setId("1");
        role.setCode("admin");

        when(roleRepository.findByCode("admin")).thenReturn(Optional.of(role));

        Optional<SysRole> result = sysRoleService.findByCode("admin");

        assertTrue(result.isPresent());
        assertEquals("admin", result.get().getCode());
    }

    @Test
    void testFindByCode_whenNotExists() {
        when(roleRepository.findByCode("nonexistent")).thenReturn(Optional.empty());

        Optional<SysRole> result = sysRoleService.findByCode("nonexistent");

        assertFalse(result.isPresent());
    }

    @Test
    void testIsAdminRole() {
        SysRole adminRole = new SysRole();
        adminRole.setCode("admin");
        assertTrue(adminRole.isAdmin());

        SysRole normalRole = new SysRole();
        normalRole.setCode("normal");
        assertFalse(normalRole.isAdmin());
    }

    @Test
    void testInitDefaultAdmin_whenNotExists() {
        when(roleRepository.findByCode("admin")).thenReturn(Optional.empty());
        when(roleRepository.save(any(SysRole.class))).thenAnswer(invocation -> {
            SysRole role = invocation.getArgument(0);
            role.setId("1");
            return role;
        });

        SysRole result = sysRoleService.initDefaultAdmin();

        assertNotNull(result);
        assertEquals("admin", result.getCode());
        assertEquals("管理员", result.getName());
        verify(roleRepository, times(1)).save(any(SysRole.class));
    }

    @Test
    void testInitDefaultAdmin_whenExists() {
        SysRole existingRole = new SysRole();
        existingRole.setId("1");
        existingRole.setCode("admin");
        existingRole.setName("管理员");

        when(roleRepository.findByCode("admin")).thenReturn(Optional.of(existingRole));

        SysRole result = sysRoleService.initDefaultAdmin();

        assertNotNull(result);
        assertEquals("admin", result.getCode());
        verify(roleRepository, never()).save(any(SysRole.class));
    }

    @Test
    void testSavePerms_shouldSetMenusAndPerms() {
        SysRole role = new SysRole();
        role.setId("1");
        role.setCode("test");
        MenuDefinition menu1 = new MenuDefinition();
        menu1.setId("sys");
        menu1.setName("系统管理");
        menu1.setPerms(Arrays.asList(perm("query"), perm("save")));

        MenuDefinition menu2 = new MenuDefinition();
        menu2.setId("sys-user");
        menu2.setName("用户管理");
        menu2.setPid("sys");

        when(sysMenuRepository.findAll()).thenReturn(Arrays.asList(menu1, menu2));
        when(roleRepository.findById("1")).thenReturn(Optional.of(role));
        when(roleRepository.save(any(SysRole.class))).thenAnswer(invocation -> invocation.getArgument(0));

        List<String> perms = Arrays.asList("sys:query", "sys:save");
        List<String> menus = Arrays.asList("sys-user");

        SysRole result = sysRoleService.savePerms("1", perms, menus);

        assertNotNull(result);
        assertEquals(perms, result.getPerms());
        assertNotNull(result.getMenus());
        assertTrue(result.getMenus().contains("sys"));
        assertTrue(result.getMenus().contains("sys-user"));
    }

    @Test
    void testSavePerms_whenNonAdminSubmitsWildcard_shouldThrow() {
        SysRole role = new SysRole();
        role.setId("2");
        role.setCode("normal");
        MenuDefinition menu = new MenuDefinition();
        menu.setId("sys-dict");
        menu.setPerms(Arrays.asList(perm("read")));

        when(sysMenuRepository.findAll()).thenReturn(Arrays.asList(menu));
        when(roleRepository.findById("2")).thenReturn(Optional.of(role));

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysRoleService.savePerms("2", Arrays.asList("*"), Arrays.asList("sys-dict")));
        assertTrue(ex.getMessage().contains("*"));
        verify(roleRepository, never()).save(any(SysRole.class));
    }

    @Test
    void testSavePerms_whenNonAdminSubmitsUnknownPerm_shouldThrow() {
        SysRole role = new SysRole();
        role.setId("2");
        role.setCode("normal");
        MenuDefinition menu = new MenuDefinition();
        menu.setId("sys-dict");
        menu.setPerms(Arrays.asList(perm("read")));

        when(sysMenuRepository.findAll()).thenReturn(Arrays.asList(menu));
        when(roleRepository.findById("2")).thenReturn(Optional.of(role));

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysRoleService.savePerms("2", Arrays.asList("sys-dict:delete"), Arrays.asList("sys-dict")));
        assertTrue(ex.getMessage().contains("无效权限码"));
        verify(roleRepository, never()).save(any(SysRole.class));
    }

    private static MenuDefinition.PermDefinition perm(String code) {
        MenuDefinition.PermDefinition permission = new MenuDefinition.PermDefinition();
        permission.setName(code);
        permission.setCode(code);
        return permission;
    }

    @Test
    void update_onlyCopiesEditableFieldsAndKeepsPermsMenus() {
        SysRole role = new SysRole();
        role.setId("5");
        role.setName("旧名称");
        role.setCode("old-code");
        role.setPerms(List.of("old:perm"));
        role.setMenus(List.of("old-menu"));

        when(roleRepository.findById("5")).thenReturn(Optional.of(role));

        SysRole input = new SysRole();
        input.setId("5");
        input.setName("新名称");
        input.setCode("new-code");
        input.setSeq(2);
        input.setRemark("备注");
        input.setEnabled(false);
        input.setPerms(List.of("evil:perm"));
        input.setMenus(List.of("evil-menu"));

        SysRole result = sysRoleService.save(input);

        assertEquals("新名称", result.getName());
        assertEquals("new-code", result.getCode());
        assertEquals(2, result.getSeq());
        assertEquals("备注", result.getRemark());
        assertFalse(result.getEnabled());
        assertEquals(List.of("old:perm"), result.getPerms());
        assertEquals(List.of("old-menu"), result.getMenus());
    }

    @Test
    void testSavePerms_whenAdminRole_shouldKeepWildcardPerms() {
        SysRole role = new SysRole();
        role.setId("1");
        role.setCode("admin");
        role.setPerms(Arrays.asList("*"));

        MenuDefinition menu1 = new MenuDefinition();
        menu1.setId("sys");
        menu1.setName("系统管理");

        when(sysMenuRepository.findAll()).thenReturn(Arrays.asList(menu1));
        when(roleRepository.findById("1")).thenReturn(Optional.of(role));
        when(roleRepository.save(any(SysRole.class))).thenAnswer(invocation -> invocation.getArgument(0));

        SysRole result = sysRoleService.savePerms("1", Arrays.asList("sys-user:read"), Arrays.asList("sys"));

        assertNotNull(result);
        assertEquals(Arrays.asList("*"), result.getPerms());
    }

    @Test
    void update_whenAdminRoleChangesCode_shouldThrow() {
        SysRole role = new SysRole();
        role.setId("1");
        role.setCode("admin");
        role.setName("管理员");

        when(roleRepository.findById("1")).thenReturn(Optional.of(role));

        SysRole input = new SysRole();
        input.setId("1");
        input.setName("管理员");
        input.setCode("mgr");
        input.setEnabled(true);

        BusinessException ex = assertThrows(BusinessException.class, () -> sysRoleService.save(input));
        assertTrue(ex.getMessage().contains("内置管理员角色"));
        assertEquals("admin", role.getCode());
        verify(roleRepository, never()).save(any(SysRole.class));
    }

    @Test
    void update_whenAdminRoleOmitsCode_shouldKeepAdminCode() {
        SysRole role = new SysRole();
        role.setId("1");
        role.setCode("admin");
        role.setName("管理员");

        when(roleRepository.findById("1")).thenReturn(Optional.of(role));

        SysRole input = new SysRole();
        input.setId("1");
        input.setName("新管理员名");
        input.setEnabled(true);

        SysRole result = sysRoleService.save(input);

        assertEquals("admin", result.getCode());
        assertEquals("新管理员名", result.getName());
    }

    @Test
    void deleteById_whenAdminRole_shouldThrow() {
        SysRole role = new SysRole();
        role.setId("1");
        role.setCode("admin");

        when(roleRepository.findById("1")).thenReturn(Optional.of(role));

        BusinessException ex = assertThrows(BusinessException.class, () -> sysRoleService.deleteById("1"));
        assertTrue(ex.getMessage().contains("内置管理员角色"));
        verify(roleRepository, never()).deleteById(anyString());
    }
}
