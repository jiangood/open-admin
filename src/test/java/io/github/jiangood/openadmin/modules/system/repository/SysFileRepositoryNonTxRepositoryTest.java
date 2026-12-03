package io.github.jiangood.openadmin.modules.system.repository;

import io.github.jiangood.openadmin.framework.enums.FileStatus;
import io.github.jiangood.openadmin.modules.system.entity.SysFile;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import java.time.LocalDateTime;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class SysFileRepositoryNonTxRepositoryTest {
    private static final String OBJECT_NAME = "public/202608/non-tx-expired.jpg";
    private static final String OBJECT_NAME_2 = "public/202608/non-tx-object-names.jpg";

    @Autowired
    private SysFileRepository sysFileRepository;

    @AfterEach
    void cleanUp() {
        for (String objectName : List.of(OBJECT_NAME, OBJECT_NAME_2)) {
            SysFile file = sysFileRepository.findByObjectName(objectName);
            if (file != null) {
                sysFileRepository.deleteById(file.getId());
            }
        }
    }

    @Test
    void updateStatusByStatusAndCreateTimeBefore_shouldRunOutsideTransaction() {
        SysFile file = new SysFile();
        file.setObjectName(OBJECT_NAME);
        sysFileRepository.save(file);

        int updated = sysFileRepository.updateStatusByStatusAndCreateTimeBefore(
                FileStatus.TEMP, FileStatus.PENDING_DELETE, LocalDateTime.now().plusMinutes(1));

        assertTrue(updated >= 1);
        assertEquals(FileStatus.PENDING_DELETE, sysFileRepository.findByObjectName(OBJECT_NAME).getStatus());
    }

    @Test
    void updateStatusByObjectNames_shouldRunOutsideTransaction() {
        SysFile file = new SysFile();
        file.setObjectName(OBJECT_NAME_2);
        sysFileRepository.save(file);

        int updated = sysFileRepository.updateStatusByObjectNames(List.of(OBJECT_NAME_2), FileStatus.PENDING_DELETE);

        assertEquals(1, updated);
        assertEquals(FileStatus.PENDING_DELETE, sysFileRepository.findByObjectName(OBJECT_NAME_2).getStatus());
    }
}
