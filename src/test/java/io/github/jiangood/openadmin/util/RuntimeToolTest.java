package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.io.File;
import java.io.IOException;

import static org.junit.jupiter.api.Assertions.*;

class RuntimeToolTest {
    private File testDir;

    @BeforeEach
    void setUp() {
        testDir = new File(System.getProperty("java.io.tmpdir"), "runtime-test");
        if (!testDir.exists()) {
            testDir.mkdirs();
        }
    }

    @AfterEach
    void tearDown() {
        if (testDir != null && testDir.exists()) {
            testDir.delete();
        }
    }

    @Test
    void testExecWithConsolePrint() throws IOException, InterruptedException {
        String[] cmd = getEchoCommand("Hello, RuntimeTool!");
        int exitCode = RuntimeTool.exec(testDir, cmd);
        assertEquals(0, exitCode);
    }

    @Test
    void testExecWithoutConsolePrint() throws IOException, InterruptedException {
        String[] cmd = getEchoCommand("Hello, RuntimeTool!");
        int exitCode = RuntimeTool.exec(testDir, false, cmd);
        assertEquals(0, exitCode);
    }

    @Test
    void testExecWithNonExistentDirectory() {
        File nonExistentDir = new File(testDir, "non-existent");
        String[] cmd = getEchoCommand("Hello");

        assertThrows(IOException.class, () -> {
            RuntimeTool.exec(nonExistentDir, cmd);
        });
    }

    @Test
    void testExecWithInvalidCommand() {
        String[] cmd = {"non-existent-command"};

        try {
            int exitCode = RuntimeTool.exec(testDir, false, cmd);
            assertNotEquals(0, exitCode);
        } catch (IOException | InterruptedException e) {
        }
    }

    private String[] getEchoCommand(String message) {
        String os = System.getProperty("os.name").toLowerCase();
        if (os.contains("win")) {
            return new String[]{"cmd", "/c", "echo", message};
        } else {
            return new String[]{"sh", "-c", "echo " + message};
        }
    }
}
