package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.modules.system.entity.SysDictItem;
import io.github.jiangood.openadmin.modules.system.entity.SysDictType;
import io.github.jiangood.openadmin.modules.system.repository.SysDictItemRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysDictTypeRepository;
import io.github.jiangood.openadmin.util.BusinessException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.test.util.ReflectionTestUtils;

import java.util.List;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SysDictServiceIntegrityTest {
    @Mock
    private SysDictItemRepository itemRepository;
    @Mock
    private SysDictTypeRepository typeRepository;

    private SysDictItemService itemService;
    private SysDictTypeService typeService;

    @BeforeEach
    void setUp() {
        itemService = new SysDictItemService(itemRepository, typeRepository);
        ReflectionTestUtils.setField(itemService, "repository", itemRepository);
        typeService = new SysDictTypeService(itemRepository);
        ReflectionTestUtils.setField(typeService, "repository", typeRepository);
    }

    @Test
    void itemSave_whenDuplicateCode_shouldThrow() {
        SysDictType type = new SysDictType();
        type.setId("type-1");
        type.setTypeCode("t1");
        SysDictItem existing = new SysDictItem();
        existing.setId("item-old");
        when(typeRepository.findByTypeCode("t1")).thenReturn(Optional.of(type));
        when(itemRepository.findByTypeCodeAndCode("t1", "A")).thenReturn(Optional.of(existing));

        SysDictItem input = new SysDictItem();
        input.setTypeCode("t1");
        input.setCode("A");
        input.setLabel("甲");

        BusinessException ex = assertThrows(BusinessException.class, () -> itemService.save(input));
        assertTrue(ex.getMessage().contains("字典项已存在"));
        verify(itemRepository, never()).save(any());
    }

    @Test
    void itemSave_whenUpdatingSelf_shouldAllow() {
        SysDictType type = new SysDictType();
        type.setId("type-1");
        type.setTypeCode("t1");
        SysDictItem existing = new SysDictItem();
        existing.setId("item-1");
        SysDictItem db = new SysDictItem();
        db.setId("item-1");
        db.setTypeCode("t1");
        db.setCode("A");
        db.setLabel("甲");
        when(typeRepository.findByTypeCode("t1")).thenReturn(Optional.of(type));
        when(itemRepository.findByTypeCodeAndCode("t1", "A")).thenReturn(Optional.of(existing));
        when(itemRepository.findById("item-1")).thenReturn(Optional.of(db));

        SysDictItem input = new SysDictItem();
        input.setId("item-1");
        input.setTypeCode(" t1 ");
        input.setCode(" A ");
        input.setLabel(" 甲改 ");

        SysDictItem result = itemService.save(input);
        assertEquals("t1", result.getTypeCode());
        assertEquals("A", result.getCode());
        assertEquals("甲改", result.getLabel());
    }

    @Test
    void itemSave_whenUnknownType_shouldThrow() {
        when(typeRepository.findByTypeCode("missing")).thenReturn(Optional.empty());
        SysDictItem input = new SysDictItem();
        input.setTypeCode("missing");
        input.setCode("X");
        input.setLabel("未知");

        BusinessException ex = assertThrows(BusinessException.class, () -> itemService.save(input));
        assertTrue(ex.getMessage().contains("字典类型不存在"));
    }

    @Test
    void itemSave_whenBlankLabel_shouldThrow() {
        SysDictItem input = new SysDictItem();
        input.setTypeCode("t1");
        input.setCode("A");
        input.setLabel("  ");

        BusinessException ex = assertThrows(BusinessException.class, () -> itemService.save(input));
        assertTrue(ex.getMessage().contains("文本不能为空"));
        verifyNoInteractions(itemRepository, typeRepository);
    }

    @Test
    void typeUpdate_whenCodeChanged_shouldMigrateItems() {
        SysDictType db = new SysDictType();
        db.setId("type-1");
        db.setTypeCode("old");
        SysDictItem item1 = new SysDictItem();
        item1.setId("i1");
        item1.setTypeCode("old");
        SysDictItem item2 = new SysDictItem();
        item2.setId("i2");
        item2.setTypeCode("old");
        List<SysDictItem> items = List.of(item1, item2);

        when(typeRepository.findById("type-1")).thenReturn(Optional.of(db));
        when(typeRepository.exists(any(Specification.class))).thenReturn(false);
        when(itemRepository.findByTypeCode("old")).thenReturn(items);

        SysDictType input = new SysDictType();
        input.setId("type-1");
        input.setTypeCode(" new ");
        input.setTypeLabel("新名称");
        input.setEnabled(true);
        input.setSeq(2);

        SysDictType result = typeService.update(input);
        assertEquals("new", result.getTypeCode());
        assertEquals("new", item1.getTypeCode());
        assertEquals("new", item2.getTypeCode());
        verify(itemRepository).saveAll(items);
    }

    @Test
    void typeUpdate_whenCodeConflicts_shouldThrow() {
        SysDictType db = new SysDictType();
        db.setId("type-1");
        db.setTypeCode("old");
        when(typeRepository.findById("type-1")).thenReturn(Optional.of(db));
        when(typeRepository.exists(any(Specification.class))).thenReturn(true);

        SysDictType input = new SysDictType();
        input.setId("type-1");
        input.setTypeCode("taken");
        input.setTypeLabel("名称");
        input.setEnabled(true);

        BusinessException ex = assertThrows(BusinessException.class, () -> typeService.update(input));
        assertTrue(ex.getMessage().contains("类型编码已存在"));
        verify(itemRepository, never()).findByTypeCode(any());
    }

    @Test
    void typeUpdate_whenClearingCodeWithItems_shouldThrow() {
        SysDictType db = new SysDictType();
        db.setId("type-1");
        db.setTypeCode("old");
        SysDictItem item = new SysDictItem();
        item.setId("i1");
        item.setTypeCode("old");
        when(typeRepository.findById("type-1")).thenReturn(Optional.of(db));
        when(itemRepository.findByTypeCode("old")).thenReturn(List.of(item));

        SysDictType input = new SysDictType();
        input.setId("type-1");
        input.setTypeCode("");
        input.setTypeLabel("名称");
        input.setEnabled(true);

        BusinessException ex = assertThrows(BusinessException.class, () -> typeService.update(input));
        assertTrue(ex.getMessage().contains("存在字典项时不能清空类型编码"));
        verify(itemRepository, never()).saveAll(any());
    }
}
