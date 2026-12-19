package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.modules.system.dto.converter.UserConverter;
import io.github.jiangood.openadmin.modules.system.dto.response.UserVO;
import io.github.jiangood.openadmin.modules.system.entity.DataPermType;
import io.github.jiangood.openadmin.modules.system.entity.SysUser;
import io.github.jiangood.openadmin.modules.system.repository.SysMenuRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysRoleRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysUserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.util.ReflectionTestUtils;

import java.time.LocalDateTime;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SysUserServiceTest {
    @Mock
    private SysUserRepository sysUserRepository;
    @Mock
    private SysRoleRepository roleRepository;
    @Mock
    private SysOrgService sysOrgService;
    @Mock
    private SysMenuRepository sysMenuRepository;
    @Mock
    private UserConverter userConverter;

    private SysUserService sysUserService;
    private PasswordEncoder passwordEncoder;

    @BeforeEach
    void setUp() {
        passwordEncoder = new BCryptPasswordEncoder();
        sysUserService = new SysUserService(sysUserRepository, roleRepository, sysOrgService,
                sysMenuRepository, userConverter, passwordEncoder);
        ReflectionTestUtils.setField(sysUserService, "repository", sysUserRepository);
    }

    @Test
    void testFindOneDto_whenUserExists() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setAccount("admin");
        user.setName("管理员");

        UserVO expectedVO = new UserVO();
        expectedVO.setId("1");
        expectedVO.setAccount("admin");
        expectedVO.setName("管理员");

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));
        when(userConverter.toResponse(user)).thenReturn(expectedVO);

        UserVO result = sysUserService.findOneDto("1");

        assertNotNull(result);
        assertEquals("admin", result.getAccount());
        assertEquals("管理员", result.getName());
        verify(sysUserRepository).findById("1");
    }

    @Test
    void testFindOneDto_whenUserNotExists() {
        when(sysUserRepository.findById("nonexistent")).thenReturn(Optional.empty());

        UserVO result = sysUserService.findOneDto("nonexistent");

        assertNull(result);
    }

    @Test
    void testFindByAccount_whenExists() {
        SysUser user = new SysUser();
        user.setAccount("admin");
        when(sysUserRepository.findByAccount("admin")).thenReturn(Optional.of(user));

        Optional<SysUser> result = sysUserService.findByAccount("admin");

        assertTrue(result.isPresent());
        assertEquals("admin", result.get().getAccount());
    }

    @Test
    void testFindByAccount_whenNotExists() {
        when(sysUserRepository.findByAccount("unknown")).thenReturn(Optional.empty());

        Optional<SysUser> result = sysUserService.findByAccount("unknown");

        assertFalse(result.isPresent());
    }

    @Test
    void testGetNameById_whenUserExists() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setName("管理员");
        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));

        String name = sysUserService.getNameById("1");

        assertEquals("管理员", name);
    }

    @Test
    void testGetNameById_whenUserNotExists() {
        when(sysUserRepository.findById("nonexistent")).thenReturn(Optional.empty());

        String name = sysUserService.getNameById("nonexistent");

        assertNull(name);
    }

    @Test
    void testGetNameById_withNullId() {
        String name = sysUserService.getNameById(null);

        assertNull(name);
        verify(sysUserRepository, never()).findById(any());
    }

    @Test
    void testDeleteById() {
        SysUser user = new SysUser();
        user.setId("1");
        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));
        doNothing().when(sysUserRepository).delete(user);

        sysUserService.deleteById("1");

        verify(sysUserRepository).delete(user);
    }

    @Test
    void testUpdate_ignoresProtectedFields() {
        SysUser db = new SysUser();
        db.setId("1");
        db.setAccount("old-account");
        db.setName("旧名称");
        db.setPassword("hashed-password");
        db.setDataPermType(DataPermType.ALL);
        db.setLastLoginTime(LocalDateTime.of(2026, 1, 1, 0, 0));
        db.setUnitId("unit-old");
        db.setOrgId("org-old");

        SysUser input = new SysUser();
        input.setId("1");
        input.setAccount("new-account");
        input.setName("新名称");
        input.setPhone("13800000000");
        input.setEmail("new@example.com");
        input.setEnabled(false);
        input.setPassword("hacked-password");
        input.setDataPermType(DataPermType.CUSTOM);
        input.setUnitId("unit-hacked");
        input.setOrgId(null);

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(db));
        when(sysUserRepository.exists(any(org.springframework.data.jpa.domain.Specification.class))).thenReturn(false);

        SysUser result = sysUserService.update(input);

        assertEquals("new-account", result.getAccount());
        assertEquals("新名称", result.getName());
        assertEquals("13800000000", result.getPhone());
        assertEquals("new@example.com", result.getEmail());
        assertFalse(result.getEnabled());
        assertEquals("hashed-password", result.getPassword());
        assertEquals(DataPermType.ALL, result.getDataPermType());
        assertEquals(LocalDateTime.of(2026, 1, 1, 0, 0), result.getLastLoginTime());
        assertNull(result.getUnitId());
        assertNull(result.getOrgId());
    }

    @Test
    void testUpdatePwd() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setPassword(passwordEncoder.encode("oldPassword"));
        user.setLastPasswordChangeTime(LocalDateTime.now());

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));
        when(sysUserRepository.save(any(SysUser.class))).thenAnswer(invocation -> invocation.getArgument(0));

        sysUserService.updatePwd("1", "oldPassword", "NewP@ss123");

        verify(sysUserRepository).save(user);
        assertTrue(passwordEncoder.matches("NewP@ss123", user.getPassword()));
        assertNotNull(user.getLastPasswordChangeTime());
    }

    @Test
    void testUpdatePwd_forceChangeSkipsOldPassword() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setPassword(passwordEncoder.encode("adminSetPassword"));

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));
        when(sysUserRepository.save(any(SysUser.class))).thenAnswer(invocation -> invocation.getArgument(0));

        sysUserService.updatePwd("1", null, "NewP@ss123");

        verify(sysUserRepository).save(user);
        assertTrue(passwordEncoder.matches("NewP@ss123", user.getPassword()));
        assertNotNull(user.getLastPasswordChangeTime());
    }

    @Test
    void testUpdatePwd_withEmptyPassword_shouldThrow() {
        assertThrows(IllegalArgumentException.class, () -> sysUserService.updatePwd("1", "oldPassword", ""));
    }

    @Test
    void testUpdatePwd_rejectsGeneratedPrefix() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setPassword(passwordEncoder.encode("adminSetPassword"));

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));

        assertThrows(IllegalStateException.class,
                () -> sysUserService.updatePwd("1", null, "GEN-Ab3!xY9_z"));
        verify(sysUserRepository, never()).save(any(SysUser.class));
    }

    @Test
    void testUpdatePwd_withWrongOldPassword_shouldThrow() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setPassword(passwordEncoder.encode("correctOldPassword"));
        user.setLastPasswordChangeTime(LocalDateTime.now());
        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));

        assertThrows(IllegalStateException.class, () -> sysUserService.updatePwd("1", "wrongOldPassword", "NewP@ss123"));
    }

    @Test
    void testResetPwd() {
        SysUser user = new SysUser();
        user.setId("1");
        String newPwd = "NewP@ss123";

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));
        when(sysUserRepository.save(any(SysUser.class))).thenAnswer(invocation -> invocation.getArgument(0));

        sysUserService.resetPwd("1", newPwd);

        verify(sysUserRepository).save(user);
        assertTrue(passwordEncoder.matches(newPwd, user.getPassword()));
        assertNull(user.getLastPasswordChangeTime());
    }

    @Test
    void testResetPwd_acceptsGeneratedPrefix() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setAccount("admin");
        String generated = io.github.jiangood.openadmin.util.PasswordTool.random();

        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));
        when(sysUserRepository.save(any(SysUser.class))).thenAnswer(invocation -> invocation.getArgument(0));

        sysUserService.resetPwd("1", generated);

        assertTrue(passwordEncoder.matches(generated, user.getPassword()));
        assertNull(user.getLastPasswordChangeTime());
    }

    @Test
    void testResetPwd_whenUserNotExists_shouldThrow() {
        when(sysUserRepository.findById("no-such-id")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class, () -> sysUserService.resetPwd("no-such-id", "NewP@ss123"));
        verify(sysUserRepository, never()).save(any(SysUser.class));
    }

    @Test
    void testFindValid() {
        SysUser user1 = new SysUser();
        user1.setEnabled(true);
        SysUser user2 = new SysUser();
        user2.setEnabled(true);

        when(sysUserRepository.findAllByEnabledTrue()).thenReturn(java.util.Arrays.asList(user1, user2));

        var result = sysUserService.findValid();

        assertEquals(2, result.size());
        verify(sysUserRepository).findAllByEnabledTrue();
    }

    @Test
    void testGrantPerm_whenUserNotExists_shouldThrow() {
        when(sysUserRepository.findById("no-such-id")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class, () -> sysUserService.grantPerm("no-such-id", null, null, null));
        verify(roleRepository, never()).findAllById(any());
    }

    @Test
    void testGetOrgPermissions_whenUserNotExists_shouldThrow() {
        when(sysUserRepository.findById("no-such-id")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class, () -> sysUserService.getOrgPermissions("no-such-id"));
    }

    @Test
    void testGetPermInfo_whenUserNotExists() {
        when(sysUserRepository.findById("no-such-id")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class, () -> sysUserService.getPermInfo("no-such-id"));
    }

    @Test
    void testUpdateInfo_whenEmailOmitted_shouldPreserveExistingValues() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setPhone("13800138000");
        user.setEmail("admin@example.com");
        user.setAvatar("preset:avatar-1");
        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));

        sysUserService.updateInfo("1", null, null, "preset:avatar-2");

        assertEquals("13800138000", user.getPhone());
        assertEquals("admin@example.com", user.getEmail());
        assertEquals("preset:avatar-2", user.getAvatar());
        verify(sysUserRepository).save(user);
    }

    @Test
    void testUpdateInfo_whenEmailAndPhoneEmpty_shouldClearThem() {
        SysUser user = new SysUser();
        user.setId("1");
        user.setPhone("13800138000");
        user.setEmail("admin@example.com");
        user.setAvatar("preset:avatar-1");
        when(sysUserRepository.findById("1")).thenReturn(Optional.of(user));

        sysUserService.updateInfo("1", "", "", "preset:avatar-2");

        assertNull(user.getPhone());
        assertNull(user.getEmail());
        assertEquals("preset:avatar-2", user.getAvatar());
        verify(sysUserRepository).save(user);
    }
}
