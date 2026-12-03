package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import static org.junit.jupiter.api.Assertions.*;

class FileToolTest {
    @TempDir
    Path tempDir;

    @Test
    void testFindParentByName() throws IOException {
        File tempDir = File.createTempFile("test", null);
        tempDir.delete();
        tempDir.mkdir();

        File parent1 = new File(tempDir, "parent1");
        parent1.mkdir();

        File parent2 = new File(parent1, "parent2");
        parent2.mkdir();

        File child = new File(parent2, "child.txt");
        child.createNewFile();

        File foundParent = FileTool.findParentByName(child, "parent2");
        assertNotNull(foundParent);
        assertEquals("parent2", foundParent.getName());

        foundParent = FileTool.findParentByName(child, "parent1");
        assertNotNull(foundParent);
        assertEquals("parent1", foundParent.getName());

        foundParent = FileTool.findParentByName(child, "non_existent");
        assertNull(foundParent);

        foundParent = FileTool.findParentByName(null, "parent1");
        assertNull(foundParent);

        child.delete();
        parent2.delete();
        parent1.delete();
        tempDir.delete();
    }

    @Test
    void testExistByMainNameWithFile() throws IOException {
        File directory = File.createTempFile("test_dir", null);
        directory.delete();
        directory.mkdir();

        File file1 = new File(directory, "test1.txt");
        file1.createNewFile();

        File file2 = new File(directory, "test2.jpg");
        file2.createNewFile();

        boolean exists = FileTool.existByMainName(directory, "test1");
        assertTrue(exists);

        exists = FileTool.existByMainName(directory, "test2");
        assertTrue(exists);

        exists = FileTool.existByMainName(directory, "non_existent");
        assertFalse(exists);

        exists = FileTool.existByMainName((File) null, "test1");
        assertFalse(exists);

        File nonExistentDir = new File("non_existent_directory");
        exists = FileTool.existByMainName(nonExistentDir, "test1");
        assertFalse(exists);

        file1.delete();
        file2.delete();
        directory.delete();
    }

    @Test
    void testExistByMainNameWithString() throws IOException {
        File directory = File.createTempFile("test_dir", null);
        directory.delete();
        directory.mkdir();

        File file1 = new File(directory, "test1.txt");
        file1.createNewFile();

        boolean exists = FileTool.existByMainName(directory.getAbsolutePath(), "test1");
        assertTrue(exists);

        exists = FileTool.existByMainName(directory.getAbsolutePath(), "non_existent");
        assertFalse(exists);

        exists = FileTool.existByMainName("non_existent_directory", "test1");
        assertFalse(exists);

        file1.delete();
        directory.delete();
    }

    @Test
    void testFindByMainName() throws IOException {
        File directory = File.createTempFile("test_dir", null);
        directory.delete();
        directory.mkdir();

        File file1 = new File(directory, "test1.txt");
        file1.createNewFile();

        File file2 = new File(directory, "test2.jpg");
        file2.createNewFile();

        File foundFile = FileTool.findByMainName(directory, "test1");
        assertNotNull(foundFile);
        assertEquals("test1.txt", foundFile.getName());

        foundFile = FileTool.findByMainName(directory, "test2");
        assertNotNull(foundFile);
        assertEquals("test2.jpg", foundFile.getName());

        foundFile = FileTool.findByMainName(directory, "non_existent");
        assertNull(foundFile);

        foundFile = FileTool.findByMainName(null, "test1");
        assertNull(foundFile);

        File nonExistentDir = new File("non_existent_directory");
        foundFile = FileTool.findByMainName(nonExistentDir, "test1");
        assertNull(foundFile);

        file1.delete();
        file2.delete();
        directory.delete();
    }

    @Test
    void testResolveUnder() throws IOException {
        Path root = tempDir.resolve("root");
        Files.createDirectories(root);

        Path resolved = FileTool.resolveUnder(root, "public/2026/a.jpg");
        assertNotNull(resolved);
        assertEquals(root.resolve("public/2026/a.jpg").toAbsolutePath().normalize(), resolved);

        assertNotNull(FileTool.resolveUnder(root, "missing.txt"));

        assertNull(FileTool.resolveUnder(root, "../escape.txt"));
        assertNull(FileTool.resolveUnder(root, "public/../../escape.txt"));
        assertNull(FileTool.resolveUnder(root, root.resolve("a.txt").toString()));
        assertNull(FileTool.resolveUnder(root, ""));
        assertNull(FileTool.resolveUnder(root, "  "));
        assertNull(FileTool.resolveUnder(root, null));
        assertNull(FileTool.resolveUnder(null, "a.txt"));
    }

    @Test
    void testExistingFile() throws IOException {
        Path root = tempDir.resolve("root2");
        Files.createDirectories(root);
        Files.writeString(root.resolve("a.txt"), "x");

        assertEquals(root.resolve("a.txt").toAbsolutePath().normalize(),
                FileTool.existingFile(root, "a.txt"));
        assertNull(FileTool.existingFile(root, "missing.txt"));
        assertNull(FileTool.existingFile(root, ".."));

        Files.createDirectories(root.resolve("dir"));
        assertNull(FileTool.existingFile(root, "dir"));
    }
}
