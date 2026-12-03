package io.github.jiangood.openadmin.util;

import cn.hutool.core.text.PasswdStrength;
import cn.hutool.core.util.RandomUtil;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.util.Assert;

public class PasswordTool {
    private PasswordTool() {
    }

    public static final String GENERATED_PREFIX = "GEN-";

    private static final int RANDOM_BODY_LENGTH = 12;

    private static final PasswordEncoder PASSWORD_ENCODER = new BCryptPasswordEncoder() ;

    public static String random() {
        String digits = "0123456789";
        String lowerCase = "abcdefghijklmnopqrstuvwxyz";
        String upperCase = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
        String specialChars = "_-!.@$^&*()+=~";

        // 确保至少包含每种类型的一个字符
        StringBuilder password = new StringBuilder();
        password.append(digits.charAt(cn.hutool.core.util.RandomUtil.randomInt(digits.length())));
        password.append(lowerCase.charAt(cn.hutool.core.util.RandomUtil.randomInt(lowerCase.length())));
        password.append(upperCase.charAt(cn.hutool.core.util.RandomUtil.randomInt(upperCase.length())));
        password.append(specialChars.charAt(cn.hutool.core.util.RandomUtil.randomInt(specialChars.length())));

        String allChars = digits + lowerCase + upperCase + specialChars;
        String pad = RandomUtil.randomString(allChars, RANDOM_BODY_LENGTH - 4);
        password.append(pad);

        return GENERATED_PREFIX + StringTool.shuffle(password.toString());
    }

    public static boolean isGenerated(String password) {
        return password != null && password.startsWith(GENERATED_PREFIX);
    }

    public static void validateUserChosen(String password) {
        Assert.state(!isGenerated(password),
                "密码不能以 " + GENERATED_PREFIX + " 开头（该前缀由系统生成密码保留）");
    }

    public static String encode(String plainText) {
        return getEncoder().encode(plainText);
    }

    public static PasswordEncoder getEncoder() {
        return PASSWORD_ENCODER;
    }

    public static void validateStrength(String password) {
        Assert.hasText(password, "密码不能为空");
        Assert.state(isAscii(password), "密码仅支持英文、数字与常见符号");
        Assert.state(isStrengthOk(password), "密码强度太低");
    }

    public static boolean isAscii(String password) {
        return password != null && password.matches("[\\x20-\\x7E]{1,64}");
    }

    public static boolean isStrengthOk(String password) {
        return PasswdStrength.getLevel(password).ordinal() > PasswdStrength.PASSWD_LEVEL.EASY.ordinal();
    }
}
