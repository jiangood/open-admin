package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.framework.config.security.LoginUser;
import io.github.jiangood.openadmin.framework.enums.FileStatus;
import io.github.jiangood.openadmin.framework.spi.DirectUploadInfo;
import io.github.jiangood.openadmin.framework.spi.FileOperator;
import io.github.jiangood.openadmin.framework.spi.ObjectMetadata;
import io.github.jiangood.openadmin.modules.system.entity.SysFile;
import io.github.jiangood.openadmin.modules.system.repository.SysFileRepository;
import io.github.jiangood.openadmin.util.BusinessException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;

import java.time.Duration;
import java.util.Collection;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SysFileServiceTempTest {
    @Mock
    private SystemProperties systemProperties;
    @Mock
    private FileOperator fileOperator;
    @Mock
    private SysFileRepository sysFileRepository;
    @Mock
    private SysUserService sysUserService;

    private SysFileService sysFileService;

    @BeforeEach
    void setUp() {
        sysFileService = new SysFileService(systemProperties, fileOperator, sysFileRepository, sysUserService);
    }

    @AfterEach
    void tearDown() {
        SecurityContextHolder.clearContext();
    }

    private void setCurrentUser(String id) {
        LoginUser user = new LoginUser("user-" + id, "pwd", List.of());
        user.setId(id);
        SecurityContextHolder.getContext().setAuthentication(
                new UsernamePasswordAuthenticationToken(user, null, user.getAuthorities()));
    }

    @Test
    void confirmTempFiles_shouldConfirmSingleFileField() {
        when(sysFileRepository.findByObjectNameIn(any())).thenReturn(List.of());
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");

        sysFileService.confirmTempFiles(doc);

        verify(sysFileRepository).updateJoinRefByObjectNames("test_doc", "doc-1", List.of("public/202607/id-a.jpg"));
        verify(sysFileRepository, never()).updateStatusByObjectNames(any(), any());
    }

    @Test
    void confirmTempFiles_shouldConfirmHtmlField() {
        when(sysFileRepository.findByObjectNameIn(any())).thenReturn(List.of());
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setContent("<p><img src=\"/api/file/public/img/202607/550e8400-e29b-41d4-a716-446655440000.jpg\">"
                + "<img src=\"/api/file/private/img/202607/550e8400-e29b-41d4-a716-446655440000.jpg\"></p>");

        sysFileService.confirmTempFiles(doc);

        verify(sysFileRepository).updateJoinRefByObjectNames("test_doc", "doc-1", List.of(
                "public/img/202607/550e8400-e29b-41d4-a716-446655440000.jpg",
                "private/img/202607/550e8400-e29b-41d4-a716-446655440000.jpg"));
    }

    @Test
    void confirmTempFiles_shouldStripQueryStringAndContextPathFromHtml() {
        when(sysFileRepository.findByObjectNameIn(any())).thenReturn(List.of());
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setContent("<img src=\"/example/file/public/img/202607/550e8400-e29b-41d4-a716-446655440000.jpg?thumb=1\">");

        sysFileService.confirmTempFiles(doc);

        verify(sysFileRepository).updateJoinRefByObjectNames("test_doc", "doc-1",
                List.of("public/img/202607/550e8400-e29b-41d4-a716-446655440000.jpg"));
    }

    @Test
    void confirmTempFiles_shouldSkipNullEntityOrMissingId() {
        sysFileService.confirmTempFiles(null);

        FileDoc noId = new FileDoc();
        noId.setCover("public/202607/id-a.jpg");
        sysFileService.confirmTempFiles(noId);

        verify(sysFileRepository, never()).updateJoinRefByObjectNames(any(), any(), any());
        verify(sysFileRepository, never()).updateStatusByObjectNames(any(), any());
    }

    @Test
    void confirmTempFiles_shouldSkipBlankFieldValues() {
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("  ");
        doc.setContent(null);

        sysFileService.confirmTempFiles(doc);

        verify(sysFileRepository, never()).updateJoinRefByObjectNames(any(), any(), any());
        verify(sysFileRepository, never()).updateStatusByObjectNames(any(), any());
    }

    @Test
    void confirmTempFiles_shouldFallbackToSnakeCaseClassNameWhenNoTableAnnotation() {
        when(sysFileRepository.findByObjectNameIn(any())).thenReturn(List.of());
        NoTableDoc doc = new NoTableDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");

        sysFileService.confirmTempFiles(doc);

        verify(sysFileRepository).updateJoinRefByObjectNames("no_table_doc", "doc-1", List.of("public/202607/id-a.jpg"));
    }

    @Test
    void discardTempFiles_shouldMarkFilesPendingDelete() throws Exception {
        stubFilePool(List.of(
                ownedFile("public/202607/id-a.jpg"), ownedFile("public/202607/550e8400-e29b-41d4-a716-446655440000.jpg"),
                ownedFile("private/202607/550e8400-e29b-41d4-a716-446655440000.jpg")));
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");
        doc.setContent("<img src=\"/api/file/public/202607/550e8400-e29b-41d4-a716-446655440000.jpg\">"
                + "<img src=\"/api/file/private/202607/550e8400-e29b-41d4-a716-446655440000.jpg\">");

        sysFileService.discardTempFiles(doc);

        verify(sysFileRepository).updateStatusByObjectNames(List.of("public/202607/id-a.jpg"), FileStatus.PENDING_DELETE);
        verify(sysFileRepository).updateStatusByObjectNames(List.of(
                "public/202607/550e8400-e29b-41d4-a716-446655440000.jpg",
                "private/202607/550e8400-e29b-41d4-a716-446655440000.jpg"), FileStatus.PENDING_DELETE);
        verify(sysFileRepository, never()).updateJoinRefByObjectNames(any(), any(), any());
        verify(fileOperator, never()).delete(any());
    }

    @Test
    void discardTempFiles_shouldReleaseUnownedFiles() throws Exception {
        SysFile unowned = new SysFile("id-a");
        unowned.setObjectName("public/202607/id-a.jpg");
        stubFilePool(List.of(unowned));
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");

        sysFileService.discardTempFiles(doc);

        verify(sysFileRepository).updateStatusByObjectNames(List.of("public/202607/id-a.jpg"), FileStatus.PENDING_DELETE);
    }

    @Test
    void discardTempFiles_shouldSkipFilesOwnedByAnotherRecord() throws Exception {
        stubFilePool(List.of(otherOwnedFile("public/202607/id-a.jpg")));
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");

        sysFileService.discardTempFiles(doc);

        verify(sysFileRepository, never()).updateStatusByObjectNames(any(), any());
    }

    @Test
    void discardTempFiles_shouldOnlyReleaseFilesOwnedByThisRecord() throws Exception {
        String htmlFile = "public/202607/44444444-4444-4444-8444-444444444444.jpg";
        stubFilePool(List.of(otherOwnedFile("public/202607/id-a.jpg"), ownedFile(htmlFile)));
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");
        doc.setContent("<img src=\"/api/file/" + htmlFile + "\">");

        sysFileService.discardTempFiles(doc);

        verify(sysFileRepository, never()).updateStatusByObjectNames(List.of("public/202607/id-a.jpg"), FileStatus.PENDING_DELETE);
        verify(sysFileRepository).updateStatusByObjectNames(List.of(htmlFile), FileStatus.PENDING_DELETE);
    }

    private void stubFilePool(List<SysFile> pool) {
        when(sysFileRepository.findByObjectNameIn(any())).thenAnswer(invocation -> {
            Collection<String> names = invocation.getArgument(0);
            return pool.stream().filter(f -> names.contains(f.getObjectName())).toList();
        });
    }

    private SysFile ownedFile(String objectName) {
        SysFile file = new SysFile();
        file.setObjectName(objectName);
        file.setJoinTable("test_doc");
        file.setJoinId("doc-1");
        return file;
    }

    private SysFile otherOwnedFile(String objectName) {
        SysFile file = new SysFile();
        file.setObjectName(objectName);
        file.setJoinTable("test_doc");
        file.setJoinId("doc-999");
        return file;
    }

    @Test
    void confirmTempFiles_shouldRejectFileOwnedByAnotherRecord() {
        when(sysFileRepository.findByObjectNameIn(any())).thenReturn(List.of(otherOwnedFile("public/202607/id-a.jpg")));
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");

        assertThrows(BusinessException.class, () -> sysFileService.confirmTempFiles(doc));

        verify(sysFileRepository, never()).updateJoinRefByObjectNames(any(), any(), any());
        verify(sysFileRepository, never()).updateStatusByObjectNames(any(), any());
    }

    @Test
    void confirmTempFiles_shouldAllowFileOwnedBySameRecord() {
        when(sysFileRepository.findByObjectNameIn(any())).thenReturn(List.of(ownedFile("public/202607/id-a.jpg")));
        FileDoc doc = new FileDoc();
        doc.setId("doc-1");
        doc.setCover("public/202607/id-a.jpg");

        sysFileService.confirmTempFiles(doc);

        verify(sysFileRepository).updateJoinRefByObjectNames("test_doc", "doc-1", List.of("public/202607/id-a.jpg"));
    }

    @Test
    void discardTempFiles_shouldSkipNullEntityOrMissingId() {
        sysFileService.discardTempFiles(null);

        FileDoc noId = new FileDoc();
        noId.setCover("public/202607/id-a.jpg");
        sysFileService.discardTempFiles(noId);

        verify(sysFileRepository, never()).updateJoinRefByObjectNames(any(), any(), any());
        verify(sysFileRepository, never()).updateStatusByObjectNames(any(), any());
    }

    static class NoTableDoc implements org.springframework.data.domain.Persistable<String> {
        @jakarta.persistence.Id
        private String id;
        @io.github.jiangood.openadmin.framework.file.FileField
        private String cover;

        @Override
        public String getId() {
            return id;
        }

        public void setId(String id) {
            this.id = id;
        }

        public String getCover() {
            return cover;
        }

        public void setCover(String cover) {
            this.cover = cover;
        }

        @Override
        public boolean isNew() {
            return id == null;
        }
    }

    @Test
    void deletePhysicalFile_shouldReturnTrueOnSuccess() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/202607/id-a.jpg");

        boolean ok = sysFileService.deletePhysicalFile(file);

        assertTrue(ok);
        verify(fileOperator).delete("public/202607/id-a.jpg");
    }

    @Test
    void deletePhysicalFile_shouldReturnFalseOnFailure() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/202607/id-a.jpg");
        doThrow(new RuntimeException("disk error")).when(fileOperator).delete("public/202607/id-a.jpg");

        boolean ok = sysFileService.deletePhysicalFile(file);

        assertFalse(ok);
    }

    @Test
    void deleteByObjectName_shouldMarkPendingDeleteThenDelete() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/202607/id-a.jpg");
        file.setStatus(FileStatus.IN_USE);
        when(sysFileRepository.findByObjectName("public/202607/id-a.jpg")).thenReturn(file);

        sysFileService.deleteByObjectName("public/202607/id-a.jpg");

        assertEquals(FileStatus.PENDING_DELETE, file.getStatus());
        verify(sysFileRepository).save(file);
        verify(fileOperator).delete("public/202607/id-a.jpg");
        verify(sysFileRepository).deleteById("id-a");
    }

    @Test
    void deleteByObjectName_shouldKeepPendingDeleteWhenPhysicalFails() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/202607/id-a.jpg");
        file.setStatus(FileStatus.IN_USE);
        when(sysFileRepository.findByObjectName("public/202607/id-a.jpg")).thenReturn(file);
        doThrow(new RuntimeException("disk error")).when(fileOperator).delete("public/202607/id-a.jpg");

        sysFileService.deleteByObjectName("public/202607/id-a.jpg");

        assertEquals(FileStatus.PENDING_DELETE, file.getStatus());
        verify(sysFileRepository).save(file);
        verify(sysFileRepository, never()).deleteById(any());
    }

    @Test
    void deleteByObjectName_shouldDoNothingWhenNotFound() {
        when(sysFileRepository.findByObjectName("public/202607/missing.jpg")).thenReturn(null);

        sysFileService.deleteByObjectName("public/202607/missing.jpg");

        verify(sysFileRepository, never()).deleteById(any());
    }

    @Test
    void deleteBatch_shouldReturnZeroOnEmptyIds() {
        assertEquals(0, sysFileService.deleteBatch(List.of()));
        assertEquals(0, sysFileService.deleteBatch(null));
        verify(sysFileRepository, never()).findAllById(any());
    }

    @Test
    void deleteBatch_shouldDeleteAllFoundFiles() throws Exception {
        SysFile fileA = new SysFile("id-a");
        fileA.setObjectName("public/202607/id-a.jpg");
        fileA.setStatus(FileStatus.IN_USE);
        SysFile fileB = new SysFile("id-b");
        fileB.setObjectName("public/202607/id-b.jpg");
        fileB.setStatus(FileStatus.IN_USE);
        when(sysFileRepository.findAllById(List.of("id-a", "id-b"))).thenReturn(List.of(fileA, fileB));

        int success = sysFileService.deleteBatch(List.of("id-a", "id-b"));

        assertEquals(2, success);
        verify(fileOperator).delete("public/202607/id-a.jpg");
        verify(fileOperator).delete("public/202607/id-b.jpg");
        verify(sysFileRepository).deleteById("id-a");
        verify(sysFileRepository).deleteById("id-b");
    }

    @Test
    void deleteBatch_shouldSkipNotFoundAndKeepPendingWhenPhysicalFails() throws Exception {
        SysFile fileA = new SysFile("id-a");
        fileA.setObjectName("public/202607/id-a.jpg");
        fileA.setStatus(FileStatus.IN_USE);
        SysFile fileB = new SysFile("id-b");
        fileB.setObjectName("public/202607/id-b.jpg");
        fileB.setStatus(FileStatus.IN_USE);
        when(sysFileRepository.findAllById(List.of("id-a", "id-b", "missing"))).thenReturn(List.of(fileA, fileB));
        lenient().doThrow(new RuntimeException("disk error")).when(fileOperator).delete("public/202607/id-b.jpg");

        int success = sysFileService.deleteBatch(List.of("id-a", "id-b", "missing"));

        assertEquals(1, success);
        assertEquals(FileStatus.PENDING_DELETE, fileB.getStatus());
        verify(sysFileRepository).deleteById("id-a");
        verify(sysFileRepository, never()).deleteById("id-b");
    }

    @Test
    void deleteFileInternal_shouldNotSaveWhenAlreadyPendingDelete() {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/202607/id-a.jpg");
        file.setStatus(FileStatus.PENDING_DELETE);

        boolean ok = sysFileService.deleteFileInternal(file);

        assertTrue(ok);
        verify(sysFileRepository, never()).save(any());
        verify(sysFileRepository).deleteById("id-a");
    }

    @Test
    void deleteFileInternal_shouldKeepPendingDeleteWhenDbDeleteFails() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/202607/id-a.jpg");
        file.setStatus(FileStatus.IN_USE);
        doThrow(new RuntimeException("db error")).when(sysFileRepository).deleteById("id-a");

        boolean ok = sysFileService.deleteFileInternal(file);

        assertFalse(ok);
        assertEquals(FileStatus.PENDING_DELETE, file.getStatus());
        verify(sysFileRepository).save(file);
        verify(fileOperator).delete("public/202607/id-a.jpg");
        verify(sysFileRepository).deleteById("id-a");
    }

    @Test
    void thumbKeyOf_shouldInsertThumbMarkBeforeSuffix() {
        assertEquals("public/img/202607/id-a.thumb.jpg", SysFileService.thumbKeyOf("public/img/202607/id-a.jpg"));
    }

    @Test
    void deletePhysicalFile_shouldAlsoDeleteThumbnail() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/img/202607/id-a.jpg");

        boolean ok = sysFileService.deletePhysicalFile(file);

        assertTrue(ok);
        verify(fileOperator).delete("public/img/202607/id-a.jpg");
        verify(fileOperator).delete("public/img/202607/id-a.thumb.jpg");
    }

    @Test
    void deletePhysicalFile_shouldIgnoreThumbnailDeleteFailure() throws Exception {
        SysFile file = new SysFile("id-a");
        file.setObjectName("public/img/202607/id-a.jpg");
        lenient().doThrow(new RuntimeException("thumb disk error")).when(fileOperator).delete("public/img/202607/id-a.thumb.jpg");

        boolean ok = sysFileService.deletePhysicalFile(file);

        assertTrue(ok);
        verify(fileOperator).delete("public/img/202607/id-a.jpg");
        verify(fileOperator).delete("public/img/202607/id-a.thumb.jpg");
    }

    @Test
    void prepareDirectUpload_shouldDeriveMimeFromSuffixIgnoringClientContentType() {
        SystemProperties.FileStorage storage = new SystemProperties.FileStorage();
        when(systemProperties.getFile()).thenReturn(storage);
        when(fileOperator.supportsDirectUpload()).thenReturn(true);
        DirectUploadInfo uploadInfo = new DirectUploadInfo();
        uploadInfo.setUrl("http://s3.local/put");
        uploadInfo.setHeaders(Map.of("Content-Type", "image/jpeg"));
        when(fileOperator.presignPut(anyString(), eq("image/jpeg"), any(Duration.class)))
                .thenReturn(uploadInfo);
        when(sysFileRepository.save(any(SysFile.class))).thenAnswer(invocation -> invocation.getArgument(0));

        Map<String, Object> result = sysFileService.prepareDirectUpload("evil.jpg", 13L, true, "text/html");

        ArgumentCaptor<SysFile> captor = ArgumentCaptor.forClass(SysFile.class);
        verify(sysFileRepository).save(captor.capture());
        assertEquals("image/jpeg", captor.getValue().getMimeType());
        assertEquals(Boolean.TRUE, result.get("supported"));
        assertEquals("put", result.get("mode"));
    }

    @Test
    void prepareDirectUpload_whenSizeExceedsLimit_shouldThrow() {
        SystemProperties.FileStorage storage = new SystemProperties.FileStorage();
        when(systemProperties.getFile()).thenReturn(storage);
        when(fileOperator.supportsDirectUpload()).thenReturn(true);

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysFileService.prepareDirectUpload("big.jpg", 20L * 1024 * 1024 + 1, true, "image/jpeg"));
        assertTrue(ex.getMessage().contains("上传文件过大"));
        verify(sysFileRepository, never()).save(any());
        verify(fileOperator, never()).presignPut(anyString(), any(), any());
    }

    @Test
    void completeDirectUpload_whenOwnerMismatch_shouldThrow() {
        setCurrentUser("u1");
        SysFile file = new SysFile("file-1");
        file.setObjectName("private/202601/file-1.jpg");
        file.setSuffix("jpg");
        file.setCreateUser("u2");
        when(sysFileRepository.findByObjectName(file.getObjectName())).thenReturn(file);

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysFileService.completeDirectUpload(file.getObjectName()));
        assertTrue(ex.getMessage().contains("无权操作该文件"));
        verify(fileOperator, never()).headObject(anyString());
    }

    @Test
    void abortDirectMultipartUpload_whenOwnerMismatch_shouldThrow() {
        setCurrentUser("u1");
        SysFile file = new SysFile("file-1");
        file.setObjectName("private/202601/file-1.mp4");
        file.setExtra1("upload-1");
        file.setCreateUser("u2");
        when(sysFileRepository.findByObjectName(file.getObjectName())).thenReturn(file);

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysFileService.abortDirectMultipartUpload(file.getObjectName(), "upload-1"));
        assertTrue(ex.getMessage().contains("无权操作该文件"));
        verify(fileOperator, never()).abortMultipartUpload(anyString(), anyString());
        assertNotEquals(FileStatus.PENDING_DELETE, file.getStatus());
    }

    @Test
    void presignDirectUploadPart_whenOwnerMismatch_shouldThrow() {
        setCurrentUser("u1");
        SysFile file = new SysFile("file-1");
        file.setObjectName("private/202601/file-1.mp4");
        file.setExtra1("upload-1");
        file.setCreateUser("u2");
        when(sysFileRepository.findByObjectName(file.getObjectName())).thenReturn(file);

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysFileService.presignDirectUploadPart(file.getObjectName(), "upload-1", 1));
        assertTrue(ex.getMessage().contains("无权操作该文件"));
        verify(fileOperator, never()).presignUploadPart(anyString(), anyString(), anyInt(), any());
    }

    @Test
    void completeDirectUpload_whenActualSizeExceedsLimit_shouldDeleteObjectAndThrow() throws Exception {
        SysFile file = new SysFile("file-1");
        file.setObjectName("private/202601/file-1.jpg");
        file.setSuffix("jpg");
        when(sysFileRepository.findByObjectName(file.getObjectName())).thenReturn(file);
        ObjectMetadata meta = new ObjectMetadata();
        meta.setExists(true);
        meta.setContentLength(20L * 1024 * 1024 + 1);
        when(fileOperator.headObject(file.getObjectName())).thenReturn(meta);

        BusinessException ex = assertThrows(BusinessException.class, () ->
                sysFileService.completeDirectUpload(file.getObjectName()));
        assertTrue(ex.getMessage().contains("上传文件过大"));
        verify(fileOperator).delete(file.getObjectName());
        verify(sysFileRepository, never()).save(any());
    }

    @Test
    void uploadImage_shouldGenerateImgDirectoryObjectNameAndSaveBoth() throws Exception {
        when(systemProperties.getFile()).thenReturn(new SystemProperties.FileStorage());

        MockMultipartFile file = new MockMultipartFile("file", "photo.jpg", "image/jpeg",
                new byte[]{(byte) 0xFF, (byte) 0xD8, 0x00, 0x10});
        MockMultipartFile thumb = new MockMultipartFile("thumb", "photo.thumb.jpg", "image/jpeg",
                new byte[]{(byte) 0xFF, (byte) 0xD8, 0x00, 0x10});
        when(sysFileRepository.save(any(SysFile.class))).thenAnswer(invocation -> invocation.getArgument(0));

        SysFile result = sysFileService.uploadImage(file, thumb, true);

        ArgumentCaptor<String> mainKey = ArgumentCaptor.forClass(String.class);
        ArgumentCaptor<String> thumbKey = ArgumentCaptor.forClass(String.class);
        verify(fileOperator, atLeastOnce()).saveFile(mainKey.capture(), any());
        verify(fileOperator, atLeastOnce()).saveFile(thumbKey.capture(), any());

        assertEquals("public/img/", result.getObjectName().substring(0, 11));
        assertTrue(result.getObjectName().endsWith(".jpg"));
        assertEquals("image", result.getType());
        assertEquals(SysFileService.thumbKeyOf(result.getObjectName()),
                thumbKey.getAllValues().stream().filter(k -> k.contains(".thumb.")).findFirst().orElse(null));
    }
}
