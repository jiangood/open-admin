package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class StringToolTest {
    @Test
    void testJoinIgnoreEmpty() {
        assertEquals("a,b,c", StringTool.joinIgnoreEmpty(',', "a", "b", "c"));
        assertEquals("a,c", StringTool.joinIgnoreEmpty(',', "a", "", "c"));
        assertEquals("a,c", StringTool.joinIgnoreEmpty(',', "a", null, "c"));
        assertEquals("", StringTool.joinIgnoreEmpty(',', "", null));
        assertEquals("", StringTool.joinIgnoreEmpty(',', (String[]) null));
    }

    @Test
    void testLastUpperLetter() {
        assertEquals(3, StringTool.lastUpperLetter("aBcDe"));
        assertEquals(-1, StringTool.lastUpperLetter("abcde"));
        assertEquals(4, StringTool.lastUpperLetter("ABCDE"));
        assertEquals(-1, StringTool.lastUpperLetter(""));
        assertEquals(-1, StringTool.lastUpperLetter(null));
    }

    @Test
    void testHasChinese() {
        assertTrue(StringTool.hasChinese("你好world"));
        assertFalse(StringTool.hasChinese("hello world"));
        assertFalse(StringTool.hasChinese(""));
        assertFalse(StringTool.hasChinese(null));
    }

    @Test
    void testAnyContains() {
        List<String> list = List.of("apple", "banana", "orange");
        assertTrue(StringTool.anyContains(list, "app"));
        assertFalse(StringTool.anyContains(list, "grape"));
        assertFalse(StringTool.anyContains(List.of(), "app"));
    }

    @Test
    void testAnyContainsWithVarargs() {
        List<String> list = List.of("apple", "banana", "orange");
        assertTrue(StringTool.anyContains(list, "app", "grape"));
        assertFalse(StringTool.anyContains(list, "grape", "pear"));
        assertFalse(StringTool.anyContains(List.of(), "app", "banana"));
    }

    @Test
    void testRemovePreAndLowerFirst() {
        assertEquals("userName", StringTool.removePreAndLowerFirst("sysUserName", "sys"));
        assertEquals("sysUserName", StringTool.removePreAndLowerFirst("sysUserName", "app"));
        assertEquals("", StringTool.removePreAndLowerFirst("", "sys"));
        assertEquals("sysUserName", StringTool.removePreAndLowerFirst("sysUserName", ""));
    }

    @Test
    void testRemovePrefix() {
        assertEquals("UserName", StringTool.removePrefix("sysUserName", "sys"));
        assertEquals("sysUserName", StringTool.removePrefix("sysUserName", "app"));
        assertEquals("", StringTool.removePrefix("", "sys"));
        assertEquals("sysUserName", StringTool.removePrefix("sysUserName", ""));
        assertNull(StringTool.removePrefix(null, "sys"));
    }

    @Test
    void testIsEmpty() {
        assertTrue(StringTool.isEmpty(""));
        assertTrue(StringTool.isEmpty(null));
        assertFalse(StringTool.isEmpty("hello"));
    }

    @Test
    void testUuid() {
        String uuid = StringTool.uuid();
        assertNotNull(uuid);
        assertEquals(32, uuid.length());
        String uuid2 = StringTool.uuid();
        assertNotEquals(uuid, uuid2);
    }

    @Test
    void testToUnderlineCase() {
        assertEquals("user_name", StringTool.toUnderlineCase("userName"));
        assertEquals("user", StringTool.toUnderlineCase("user"));
        assertEquals("user_name_age", StringTool.toUnderlineCase("userNameAge"));
    }

    @Test
    void testRemoveLastWord() {
        assertEquals("user", StringTool.removeLastWord("userName"));
        assertEquals("user", StringTool.removeLastWord("user"));
        assertEquals("", StringTool.removeLastWord(""));
        assertNull(StringTool.removeLastWord(null));
    }
}
