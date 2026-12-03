package io.github.jiangood.openadmin.util.tree.drop;

import io.github.jiangood.openadmin.util.dto.DropEvent;
import io.github.jiangood.openadmin.util.dto.TreeOption;
import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class TreeDropToolTest {
    @Test
    void testOnDropWithInsidePosition() {
        List<TreeOption> tree = createTestTree();
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("2");
        event.setDropPosition(0);
        event.setDropToGap(false);

        DropResult result = TreeDropTool.onDrop(event, tree);

        assertNotNull(result);
        assertEquals("2", result.parentKey);
        assertNotNull(result.sortedKeys);
        assertEquals(1, result.sortedKeys.size());
        assertEquals("3", result.sortedKeys.get(0));
    }

    @Test
    void testOnDropWithTopPosition() {
        List<TreeOption> tree = createTestTree();
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("2");
        event.setDropPosition(-1);
        event.setDropToGap(true);

        DropResult result = TreeDropTool.onDrop(event, tree);

        assertNotNull(result);
        assertEquals("1", result.parentKey);
        assertNotNull(result.sortedKeys);
        assertEquals(2, result.sortedKeys.size());
        assertEquals("3", result.sortedKeys.get(0));
        assertEquals("2", result.sortedKeys.get(1));
    }

    @Test
    void testOnDropWithBottomPosition() {
        List<TreeOption> tree = createTestTree();
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("2");
        event.setDropPosition(1);
        event.setDropToGap(true);

        DropResult result = TreeDropTool.onDrop(event, tree);

        assertNotNull(result);
        assertEquals("1", result.parentKey);
        assertNotNull(result.sortedKeys);
        assertEquals(2, result.sortedKeys.size());
        assertEquals("2", result.sortedKeys.get(0));
        assertEquals("3", result.sortedKeys.get(1));
    }

    @Test
    void testOnDropWithRootLevel() {
        List<TreeOption> tree = createTestTree();
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("1");
        event.setDropPosition(1);
        event.setDropToGap(true);

        DropResult result = TreeDropTool.onDrop(event, tree);

        assertNotNull(result);
        assertNull(result.parentKey);
        assertNotNull(result.sortedKeys);
        assertEquals(2, result.sortedKeys.size());
        assertEquals("1", result.sortedKeys.get(0));
        assertEquals("3", result.sortedKeys.get(1));
    }

    @Test
    void testOnDropWithNonExistentDragNode() {
        List<TreeOption> tree = createTestTree();
        DropEvent event = new DropEvent();
        event.setDragKey("999");
        event.setDropKey("2");
        event.setDropPosition(0);
        event.setDropToGap(false);

        assertThrows(Exception.class, () -> {
            TreeDropTool.onDrop(event, tree);
        });
    }

    @Test
    void testOnDropWithNonExistentDropNode() {
        List<TreeOption> tree = createTestTree();
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("999");
        event.setDropPosition(0);
        event.setDropToGap(false);

        assertThrows(Exception.class, () -> {
            TreeDropTool.onDrop(event, tree);
        });
    }

    @Test
    void testResortWithInsidePosition() {
        List<String> list = new ArrayList<>();
        list.add("2");
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("2");
        event.setDropPosition(0);
        event.setDropPositionEnum(DropEvent.DropPositionEnum.INSIDE);

        List<String> result = TreeDropTool.resort(list, event);

        assertNotNull(result);
        assertEquals(2, result.size());
        assertEquals("3", result.get(0));
        assertEquals("2", result.get(1));
    }

    @Test
    void testResortWithTopPosition() {
        List<String> list = new ArrayList<>();
        list.add("1");
        list.add("2");
        list.add("4");
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("2");
        event.setDropPosition(-1);
        event.setDropPositionEnum(DropEvent.DropPositionEnum.TOP);

        List<String> result = TreeDropTool.resort(list, event);

        assertNotNull(result);
        assertEquals(4, result.size());
        assertEquals("1", result.get(0));
        assertEquals("3", result.get(1));
        assertEquals("2", result.get(2));
        assertEquals("4", result.get(3));
    }

    @Test
    void testResortWithBottomPosition() {
        List<String> list = new ArrayList<>();
        list.add("1");
        list.add("2");
        list.add("4");
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("2");
        event.setDropPosition(1);
        event.setDropPositionEnum(DropEvent.DropPositionEnum.BOTTOM);

        List<String> result = TreeDropTool.resort(list, event);

        assertNotNull(result);
        assertEquals(4, result.size());
        assertEquals("1", result.get(0));
        assertEquals("2", result.get(1));
        assertEquals("3", result.get(2));
        assertEquals("4", result.get(3));
    }

    @Test
    void testResortWithExistingKey() {
        List<String> list = new ArrayList<>();
        list.add("1");
        list.add("2");
        list.add("3");
        DropEvent event = new DropEvent();
        event.setDragKey("3");
        event.setDropKey("1");
        event.setDropPosition(1);
        event.setDropPositionEnum(DropEvent.DropPositionEnum.BOTTOM);

        List<String> result = TreeDropTool.resort(list, event);

        assertNotNull(result);
        assertEquals(3, result.size());
        assertEquals("1", result.get(0));
        assertEquals("3", result.get(1));
        assertEquals("2", result.get(2));
    }

    @Test
    void testResortWithEmptyList() {
        List<String> list = new ArrayList<>();
        DropEvent event = new DropEvent();
        event.setDragKey("1");
        event.setDropKey("2");
        event.setDropPosition(0);
        event.setDropPositionEnum(DropEvent.DropPositionEnum.INSIDE);

        List<String> result = TreeDropTool.resort(list, event);

        assertNotNull(result);
        assertEquals(1, result.size());
        assertEquals("1", result.get(0));
    }

    private List<TreeOption> createTestTree() {
        List<TreeOption> tree = new ArrayList<>();

        TreeOption node1 = new TreeOption();
        node1.setKey("1");
        node1.setTitle("Node 1");

        TreeOption node2 = new TreeOption();
        node2.setKey("2");
        node2.setTitle("Node 2");
        node2.setParentKey("1");

        TreeOption node3 = new TreeOption();
        node3.setKey("3");
        node3.setTitle("Node 3");
        node3.setParentKey("2");

        List<TreeOption> children1 = new ArrayList<>();
        children1.add(node2);
        node1.setChildren(children1);

        List<TreeOption> children2 = new ArrayList<>();
        children2.add(node3);
        node2.setChildren(children2);

        tree.add(node1);
        return tree;
    }
}
