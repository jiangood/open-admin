package io.github.jiangood.openadmin.util;

import cn.hutool.core.text.CharSequenceUtil;
import cn.hutool.core.util.CharUtil;
import cn.hutool.core.util.PrimitiveArrayUtil;
import cn.hutool.core.util.RandomUtil;
import com.google.common.base.CaseFormat;

import java.util.List;
import java.util.UUID;

public class StringTool {
    private StringTool() {
    }

    public static String shuffle(String str) {
        if (CharSequenceUtil.isEmpty(str) || str.length() <= 1) {
            return str;
        }

        char[] chars = str.toCharArray();

        chars = PrimitiveArrayUtil.shuffle(chars);
        for (int i = chars.length - 1; i > 0; i--) {
            int j = RandomUtil.randomInt(i + 1);
            char temp = chars[i];
            chars[i] = chars[j];
            chars[j] = temp;
        }
        return new String(chars);
    }

    public static String joinIgnoreEmpty(char conjunction, String... arr) {
        if (arr == null || arr.length == 0) {
            return "";
        }
        StringBuilder sb = new StringBuilder();
        for (String s : arr) {
            if (s != null && !s.isEmpty()) {
                sb.append(s).append(conjunction);
            }
        }
        if (sb.isEmpty()) {
            return "";
        }
        return sb.deleteCharAt(sb.length() - 1).toString();
    }

    public static int lastUpperLetter(String str) {
        if (isEmpty(str)) {
            return -1;
        }
        int len = str.length();

        for (int i = len - 1; i >= 0; i--) {
            char c = str.charAt(i);
            if (CharUtil.isLetterUpper(c)) {
                return i;
            }
        }
        return -1;
    }

    public static boolean hasChinese(String text) {
        if (text == null) {
            return false;
        }
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            if (c >= '\u4e00' && c <= '\u9fff') {
                return true;
            }
        }
        return false;
    }

    public static boolean anyContains(List<String> list, String search) {
        for (String str : list) {
            if (str.contains(search)) {
                return true;
            }
        }

        return false;
    }

    public static boolean anyContains(List<String> list, String... search) {
        for (String str : list) {
            for (String searchItem : search) {
                if (str.contains(searchItem)) {
                    return true;
                }
            }
        }

        return false;
    }

    public static String removePreAndLowerFirst(String str, String prefix) {
        if (isEmpty(str)) {
            return str;
        }
        str = removePrefix(str, prefix);
        if (isEmpty(str)) {
            return str;
        }
        return str.substring(0, 1).toLowerCase() + str.substring(1);
    }

    public static String removePrefix(String str, String prefix) {
        if (isEmpty(str) || isEmpty(prefix) || !str.startsWith(prefix)) {
            return str;
        }

        return str.substring(prefix.length());
    }

    public static boolean isEmpty(String str) {
        return str == null || str.isEmpty();
    }

    public static String uuid() {
        return UUID.randomUUID().toString().replace("-", "");
    }

    public static String toUnderlineCase(String str) {
        return CaseFormat.LOWER_CAMEL.to(CaseFormat.LOWER_UNDERSCORE, str);
    }

    public static String removeLastWord(String str) {
        if (str == null || str.isEmpty()) {
            return str;
        }

        for (int i = str.length() - 1; i >= 0; i--) {
            if (Character.isUpperCase(str.charAt(i))) {
                return str.substring(0, i);
            }
        }

        return str;
    }
}
