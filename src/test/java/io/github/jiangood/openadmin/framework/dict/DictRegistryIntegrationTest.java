package io.github.jiangood.openadmin.framework.dict;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

@SpringBootTest
class DictRegistryIntegrationTest {
    @Autowired
    private DictRegistry dictRegistry;

    @Test
    void frameworkEnumsAreAvailableAsDicts() {
        List<DictItemVO> all = dictRegistry.getAllItems();
        Map<String, List<DictItemVO>> byType = all.stream()
                .collect(Collectors.groupingBy(DictItemVO::getTypeCode));
        for (String typeCode : List.of("approveStatus", "sex", "yesNo", "dataPermType", "fileStatus")) {
            assertTrue(byType.containsKey(typeCode), "字典类型应存在: " + typeCode);
        }
    }

    @Test
    void sexDictMatchesEnum() {
        List<DictItemVO> items = dictRegistry.getAllItems().stream()
                .filter(i -> "sex".equals(i.getTypeCode()))
                .toList();
        Map<String, String> labels = items.stream()
                .collect(Collectors.toMap(DictItemVO::getCode, DictItemVO::getLabel));
        assertEquals(4, items.size());
        assertEquals("男", labels.get("MALE"));
        assertEquals("女", labels.get("FEMALE"));
        assertEquals("未知", labels.get("UNKNOWN"));
        assertEquals("其他", labels.get("OTHER"));
    }

    @Test
    void approveStatusItemsKeepColors() {
        Map<String, DictItemVO> byCode = dictRegistry.getAllItems().stream()
                .filter(i -> "approveStatus".equals(i.getTypeCode()))
                .collect(Collectors.toMap(DictItemVO::getCode, i -> i));
        assertEquals("审核通过", byCode.get("APPROVED").getLabel());
        assertEquals("SUCCESS", byCode.get("APPROVED").getColor());
    }
}
