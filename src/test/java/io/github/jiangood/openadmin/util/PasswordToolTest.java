package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.password.PasswordEncoder;
import static org.junit.jupiter.api.Assertions.*;

class PasswordToolTest {
    @Test
    void testRandom() {
        for (int i = 0; i < 1000; i++) {
            String password1 = PasswordTool.random();
            assertNotNull(password1);
            assertFalse(password1.isEmpty());

            assertEquals(16, password1.length());
            assertTrue(password1.startsWith(PasswordTool.GENERATED_PREFIX), "随机密码应以 GEN- 开头");
            assertTrue(PasswordTool.isGenerated(password1));

            String password2 = PasswordTool.random();
            String password3 = PasswordTool.random();

            assertNotNull(password2);
            assertNotNull(password3);
            assertNotEquals(password1, password2, "多次生成的随机密码应该不同");
            assertNotEquals(password2, password3, "多次生成的随机密码应该不同");
            assertNotEquals(password1, password3, "多次生成的随机密码应该不同");

            boolean hasLetter = false;
            boolean hasNumber = false;
            boolean hasSpecialChar = false;

            for (char c : password1.toCharArray()) {
                if (Character.isLetter(c)) hasLetter = true;
                if (Character.isDigit(c)) hasNumber = true;
                if (!Character.isLetterOrDigit(c)) hasSpecialChar = true;
            }

            assertTrue(hasLetter, "随机密码应该包含字母");
            assertTrue(hasNumber, "随机密码应该包含数字");
            assertTrue(hasSpecialChar, "随机密码应该包含特殊字符");
        }
    }

    @Test
    void testEncode() {
        String plainPassword = "testPassword123";
        String encodedPassword1 = PasswordTool.encode(plainPassword);

        assertNotNull(encodedPassword1);
        assertFalse(encodedPassword1.isEmpty());
        assertNotEquals(plainPassword, encodedPassword1, "加密后的密码应该与原密码不同");

        String encodedPassword2 = PasswordTool.encode(plainPassword);
        String encodedPassword3 = PasswordTool.encode(plainPassword);

        assertNotNull(encodedPassword2);
        assertNotNull(encodedPassword3);
        assertNotEquals(encodedPassword1, encodedPassword2, "同一密码多次加密应该产生不同的结果");
        assertNotEquals(encodedPassword2, encodedPassword3, "同一密码多次加密应该产生不同的结果");

        String differentPassword = "differentPassword456";
        String encodedDifferent = PasswordTool.encode(differentPassword);

        assertNotEquals(encodedPassword1, encodedDifferent, "不同密码的加密结果应该不同");

        String emptyPassword = "";
        String encodedEmpty = PasswordTool.encode(emptyPassword);
        assertNotNull(encodedEmpty);

        PasswordEncoder encoder = PasswordTool.getEncoder();
        assertNotNull(encoder);

        assertTrue(encoder.matches(plainPassword, encodedPassword1), "密码应该匹配");
        assertFalse(encoder.matches("wrongPassword", encodedPassword1), "错误密码不应该匹配");

        assertFalse(encoder.matches(plainPassword, plainPassword), "密码相同时应该返回false");
    }

    @Test
    void testGetPasswordEncoder() {
        PasswordEncoder encoder = PasswordTool.getEncoder();

        assertNotNull(encoder);

        String password = "testPassword";
        String encoded = encoder.encode(password);

        assertNotNull(encoded);
        assertFalse(encoded.isEmpty());
        assertTrue(encoder.matches(password, encoded), "编码器应该正确匹配密码");
        assertFalse(encoder.matches("wrongPassword", encoded), "编码器应该拒绝错误密码");
    }

    @Test
    void testIsStrengthOk() {
        assertFalse(PasswordTool.isStrengthOk("123"), "纯数字密码应该被认为是弱密码");
        assertFalse(PasswordTool.isStrengthOk("abc"), "纯字母密码应该被认为是弱密码");
        assertFalse(PasswordTool.isStrengthOk("abc123"), "简单字母数字组合应该被认为是弱密码");
        assertFalse(PasswordTool.isStrengthOk("123456"), "连续数字应该被认为是弱密码");
        assertFalse(PasswordTool.isStrengthOk("password"), "常见单词应该被认为是弱密码");

        assertTrue(PasswordTool.isStrengthOk("abc123!"), "包含特殊字符的密码应该被认为是中等强度");
        assertTrue(PasswordTool.isStrengthOk("Abc123!"), "包含大小写字母、数字和特殊字符的密码应该被认为是中等强度");

        assertTrue(PasswordTool.isStrengthOk("Abcdef123!@#"), "复杂密码应该被认为是强密码");
        assertTrue(PasswordTool.isStrengthOk("MyP@ssw0rd!23"), "复杂密码应该被认为是强密码");

        assertThrows(IllegalArgumentException.class, () -> PasswordTool.isStrengthOk(""), "空密码应该抛出IllegalArgumentException");

        assertThrows(IllegalArgumentException.class, () -> PasswordTool.isStrengthOk(null), "null密码应该抛出IllegalArgumentException");

        String randomPassword = PasswordTool.random();
        assertTrue(PasswordTool.isStrengthOk(randomPassword), "随机生成的密码应该满足强度要求");
    }

    @Test
    void testIsGenerated() {
        assertTrue(PasswordTool.isGenerated(PasswordTool.random()));
        assertTrue(PasswordTool.isGenerated("GEN-abc123!"));
        assertFalse(PasswordTool.isGenerated("Abc123!@#"));
        assertFalse(PasswordTool.isGenerated("gen-abc123!"));
        assertFalse(PasswordTool.isGenerated(null));
    }

    @Test
    void testValidateUserChosenRejectsGeneratedPrefix() {
        assertThrows(IllegalStateException.class, () -> PasswordTool.validateUserChosen("GEN-abc123!"),
                "用户设置的密码不允许使用 GEN- 前缀");
        assertDoesNotThrow(() -> PasswordTool.validateUserChosen("Abc123!@#"));
    }

    @Test
    void testIsAscii() {
        assertTrue(PasswordTool.isAscii("Abc123!@#"), "ASCII 密码应该通过");
        assertFalse(PasswordTool.isAscii("密码123"), "中文密码应该被拒绝");
        assertFalse(PasswordTool.isAscii("abc😀"), "emoji 密码应该被拒绝");
        assertFalse(PasswordTool.isAscii("a".repeat(65)), "超长 ASCII 密码应该被拒绝");
        assertTrue(PasswordTool.isAscii("a".repeat(64)), "64 位 ASCII 密码应该通过");
        assertFalse(PasswordTool.isAscii(""), "空密码应该被拒绝");
        assertFalse(PasswordTool.isAscii(null), "null 密码应该被拒绝");
    }

    @Test
    void testValidateStrengthRejectsNonAscii() {
        assertThrows(IllegalStateException.class, () -> PasswordTool.validateStrength("密码123"), "中文密码应该抛出IllegalStateException");

        assertThrows(IllegalStateException.class, () -> PasswordTool.validateStrength("abc😀!@#"), "emoji 密码应该抛出IllegalStateException");

        assertThrows(IllegalStateException.class, () -> PasswordTool.validateStrength("Abc123!@#" + "a".repeat(60)),
                "超长 ASCII 密码应该抛出IllegalStateException");

        assertDoesNotThrow(() -> PasswordTool.validateStrength("MyP@ssw0rd!23"), "正常 ASCII 密码不应抛出异常");
    }

    @Test
    void testValidateStrength() {
        assertDoesNotThrow(() -> PasswordTool.validateStrength("Abc123!@#"), "强密码验证不应该抛出异常");

        assertDoesNotThrow(() -> PasswordTool.validateStrength("MyP@ssw0rd!23"), "强密码验证不应该抛出异常");

        assertThrows(IllegalStateException.class, () -> PasswordTool.validateStrength("123"), "弱密码验证应该抛出IllegalStateException");

        assertThrows(IllegalStateException.class, () -> PasswordTool.validateStrength("abc"), "弱密码验证应该抛出IllegalStateException");

        assertThrows(IllegalStateException.class, () -> PasswordTool.validateStrength("password"), "弱密码验证应该抛出IllegalStateException");

        assertThrows(IllegalArgumentException.class, () -> PasswordTool.validateStrength(""), "空密码验证应该抛出异常");

        assertThrows(IllegalArgumentException.class, () -> PasswordTool.validateStrength(null), "null密码验证应该抛出异常");
    }
}
