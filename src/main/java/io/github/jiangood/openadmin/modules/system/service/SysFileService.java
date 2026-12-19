package io.github.jiangood.openadmin.modules.system.service;

import cn.hutool.core.date.DateUtil;
import cn.hutool.core.io.FileTypeUtil;
import cn.hutool.core.io.FileUtil;
import cn.hutool.core.io.file.FileNameUtil;
import cn.hutool.core.util.ObjectUtil;
import cn.hutool.core.text.CharSequenceUtil;
import cn.hutool.core.util.StrUtil;
import cn.hutool.http.HttpUtil;
import io.github.jiangood.openadmin.framework.auth.LoginTool;
import io.github.jiangood.openadmin.framework.file.FileField;
import io.github.jiangood.openadmin.util.BusinessException;
import io.github.jiangood.openadmin.util.DownloadTool;
import io.github.jiangood.openadmin.util.IdTool;
import io.github.jiangood.openadmin.util.RequestTool;
import io.github.jiangood.openadmin.framework.enums.FileStatus;
import io.github.jiangood.openadmin.framework.config.SystemProperties;
import io.github.jiangood.openadmin.modules.system.SysFileConstants;
import io.github.jiangood.openadmin.modules.system.dto.SysFileFolderNode;
import io.github.jiangood.openadmin.modules.system.entity.SysFile;
import io.github.jiangood.openadmin.framework.spi.CompletedUploadPart;
import io.github.jiangood.openadmin.framework.spi.DirectUploadInfo;
import io.github.jiangood.openadmin.framework.spi.FileOperator;
import io.github.jiangood.openadmin.framework.spi.ObjectMetadata;
import io.github.jiangood.openadmin.framework.spi.UploadPartInfo;
import io.github.jiangood.openadmin.modules.system.repository.SysFileRepository;
import jakarta.persistence.Table;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.apache.commons.io.FileUtils;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Persistable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.http.MediaType;
import org.springframework.http.MediaTypeFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.Assert;
import org.springframework.util.ReflectionUtils;
import org.springframework.util.unit.DataSize;
import org.springframework.web.multipart.MultipartFile;

import java.io.*;
import java.lang.reflect.Field;
import java.time.Duration;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

@RequiredArgsConstructor
@Service
@Slf4j
public class SysFileService {
    private final SystemProperties systemProperties;
    private final FileOperator fileOperator;
    private final SysFileRepository sysFileRepository;
    private final SysUserService sysUserService;

    @Value("${spring.servlet.multipart.max-file-size:20MB}")
    private String maxUploadSize = "20MB";

    public String getPreviewUrl(String objectName) {
        String contextPath = Optional.ofNullable(RequestTool.currentRequest())
                .map(HttpServletRequest::getContextPath)
                .orElse("");
        return contextPath + SysFileConstants.FILE_URL_PATTERN.replace("{objectName}", objectName);
    }

    @Transactional
    public void deleteByObjectName(String objectName) {
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        if (sysFile == null) {
            return;
        }
        deleteFileInternal(sysFile);
    }

    @Transactional
    public int deleteBatch(Collection<String> ids) {
        if (ids == null || ids.isEmpty()) {
            return 0;
        }
        int success = 0;
        for (SysFile file : sysFileRepository.findAllById(ids)) {
            if (deleteFileInternal(file)) {
                success++;
            }
        }
        return success;
    }

    @Transactional
    public boolean deleteFileInternal(SysFile file) {
        if (file.getStatus() != FileStatus.PENDING_DELETE) {
            file.setStatus(FileStatus.PENDING_DELETE);
            sysFileRepository.save(file);
        }
        if (!deletePhysicalFile(file)) {
            return false;
        }
        try {
            sysFileRepository.deleteById(file.getId());
            return true;
        } catch (Exception e) {
            log.error("删除文件记录失败，保留待删除状态以便重试: id={}, error={}", file.getId(), e.getMessage());
            return false;
        }
    }

    public boolean deletePhysicalFile(SysFile file) {
        try {
            fileOperator.delete(file.getObjectName());
        } catch (Exception e) {
            log.error("删除物理文件失败: objectName={}, error={}", file.getObjectName(), e.getMessage());
            return false;
        }
        try {
            fileOperator.delete(thumbKeyOf(file.getObjectName()));
        } catch (Exception e) {
            log.warn("删除缩略图失败: objectName={}, error={}", file.getObjectName(), e.getMessage());
        }
        return true;
    }

    public static String thumbKeyOf(String objectName) {
        int idx = objectName.lastIndexOf('.');
        if (idx < 0) {
            return objectName + SysFileConstants.THUMB_MARK;
        }
        return objectName.substring(0, idx) + SysFileConstants.THUMB_MARK + objectName.substring(idx);
    }

    public SysFile uploadFile(byte[] data, String originalFilename) throws Exception {
        return this.uploadFile(data, originalFilename, true);
    }

    public SysFile uploadFile(byte[] data, String originalFilename, boolean isPublic) throws Exception {
        return this.uploadFile(new ByteArrayInputStream(data), originalFilename, data.length, isPublic);
    }

    public SysFile uploadWebFile(String origUrl) throws Exception {
        return uploadWebFile(origUrl, true);
    }

    public SysFile uploadWebFile(String origUrl, boolean isPublic) throws Exception {
        log.info("准备上传网络文件 {}", origUrl);
        File tempFile = new File(FileUtil.getTmpDir(), FileNameUtil.mainName(origUrl));

        long size = HttpUtil.downloadFile(origUrl, tempFile);
        log.info("下载文件完成 {}", FileUtil.readableFileSize(size));

        String suffix = FileNameUtil.getSuffix(origUrl);
        if (CharSequenceUtil.isEmpty(suffix)) {
            suffix = FileTypeUtil.getType(tempFile);
            tempFile = FileUtil.rename(tempFile, tempFile.getName() + "." + suffix, true);
        }

        SysFile sysFile = this.uploadFile(tempFile, isPublic);
        FileUtil.del(tempFile);

        sysFile.setOrigUrl(origUrl);
        sysFileRepository.save(sysFile);

        return sysFile;
    }

    public SysFile uploadFile(File file) throws Exception {
        return uploadFile(file, true);
    }

    public SysFile uploadFile(File file, boolean isPublic) throws Exception {
        String suffix = FileNameUtil.getSuffix(file);
        if (CharSequenceUtil.isEmpty(suffix) || "tmp".equals(suffix)) {
            suffix = FileTypeUtil.getType(file, true);
        }

        String name = FileNameUtil.mainName(file) + "." + suffix;
        try (InputStream is = new FileInputStream(file)) {
            return this.uploadFile(is, name, file.length(), isPublic);
        }
    }

    public SysFile uploadFile(MultipartFile file) throws Exception {
        return uploadFile(file, true);
    }

    public SysFile uploadFile(MultipartFile file, boolean isPublic) throws Exception {
        InputStream is = file.getInputStream();
        String name = file.getOriginalFilename();
        return this.uploadFile(is, name, file.getSize(), isPublic);
    }

    public SysFile uploadFile(InputStream is, String originalFilename, long size) throws Exception {
        return uploadFile(is, originalFilename, size, true);
    }

    public SysFile uploadFile(InputStream is, String originalFilename, long size, boolean isPublic) throws Exception {
        log.info("上传文件:{} 大小:{}", originalFilename, FileUtil.readableFileSize(size));

        String suffix = validateAndGetSuffix(is, originalFilename);

        String id = IdTool.uuidV7();

        String objectName = genObjectName(id, suffix, isPublic);

        SysFile sysFile = new SysFile();
        sysFile.setOriginName(originalFilename);
        sysFile.setSuffix(suffix);
        sysFile.setSize(size);
        sysFile.setObjectName(objectName);

        MediaType mediaType = MediaTypeFactory.getMediaType("." + suffix).orElse(null);
        if (mediaType != null) {
            sysFile.setMimeType(mediaType.toString());
        }

        File tempFile = FileUtil.createTempFile("." + suffix, true);
        FileUtils.copyInputStreamToFile(is, tempFile);

        fileOperator.saveFile(objectName, tempFile);
        FileUtil.del(tempFile);

        sysFile = sysFileRepository.save(sysFile);

        log.debug("上传文件结束 {}", objectName);

        return sysFile;
    }

    public SysFile uploadImage(MultipartFile file, MultipartFile thumb, boolean isPublic) throws Exception {
        log.info("上传图片:{} 大小:{}, 缩略图:{} 大小:{}",
                file.getOriginalFilename(), FileUtil.readableFileSize(file.getSize()),
                thumb.getOriginalFilename(), FileUtil.readableFileSize(thumb.getSize()));

        String fileSuffix = validateAndGetSuffix(file.getInputStream(), file.getOriginalFilename());
        String thumbSuffix = validateAndGetSuffix(thumb.getInputStream(), thumb.getOriginalFilename());

        String id = IdTool.uuidV7();
        String objectName = genObjectName(id, fileSuffix, isPublic, true);
        String thumbObjectName = thumbKeyOf(objectName);

        File tempFile = FileUtil.createTempFile("." + fileSuffix, true);
        FileUtils.copyInputStreamToFile(file.getInputStream(), tempFile);
        fileOperator.saveFile(objectName, tempFile);
        FileUtil.del(tempFile);

        File tempThumb = FileUtil.createTempFile("." + thumbSuffix, true);
        FileUtils.copyInputStreamToFile(thumb.getInputStream(), tempThumb);
        fileOperator.saveFile(thumbObjectName, tempThumb);
        FileUtil.del(tempThumb);

        SysFile sysFile = new SysFile();
        sysFile.setOriginName(file.getOriginalFilename());
        sysFile.setSuffix(fileSuffix);
        sysFile.setSize(file.getSize());
        sysFile.setObjectName(objectName);

        MediaType mediaType = MediaTypeFactory.getMediaType("." + fileSuffix).orElse(null);
        if (mediaType != null) {
            sysFile.setMimeType(mediaType.toString());
        }
        sysFile.setType("image");

        sysFile = sysFileRepository.save(sysFile);

        log.debug("上传图片结束 {}", objectName);

        return sysFile;
    }

    private String validateAndGetSuffix(InputStream is, String originalFilename) throws Exception {
        String suffix = null;
        if (ObjectUtil.isNotEmpty(originalFilename)) {
            suffix = CharSequenceUtil.subAfter(originalFilename, ".", true);
        }

        if (!is.markSupported()) {
            is = new BufferedInputStream(is);
        }
        is.mark(64);
        String magicType = FileTypeUtil.getType(is);
        is.reset();

        if (CharSequenceUtil.isNotEmpty(magicType) && isBlockedMagicType(magicType)) {
            throw new IllegalArgumentException("文件类型" + magicType + "不允许上传");
        }

        if ("webp".equals(magicType)) {
            log.warn("上传文件真实类型为 webp");
            if (CharSequenceUtil.isNotEmpty(suffix) && !"webp".equalsIgnoreCase(suffix)) {
                log.info("文件后缀修正: {} -> webp (文件头检测)", suffix);
                suffix = "webp";
            }
        }

        if (CharSequenceUtil.isEmpty(suffix) && CharSequenceUtil.isNotEmpty(magicType)) {
            suffix = magicType;
        }

        Assert.hasText(suffix, "解析后缀失败");
        Set<String> allowSet = Set.of(systemProperties.getFile().getAllowUpload().split(","));
        Assert.state(allowSet.contains(suffix.toLowerCase()), "文件格式" + suffix + "不允许上传");
        return suffix.toLowerCase();
    }

    private String validateSuffixByName(String originalFilename) {
        String suffix = null;
        if (ObjectUtil.isNotEmpty(originalFilename)) {
            suffix = CharSequenceUtil.subAfter(originalFilename, ".", true);
        }
        Assert.hasText(suffix, "解析后缀失败");
        Set<String> allowSet = Set.of(systemProperties.getFile().getAllowUpload().split(","));
        Assert.state(allowSet.contains(suffix.toLowerCase()), "文件格式" + suffix + "不允许上传");
        return suffix.toLowerCase();
    }

    public SysFile getFileAndStream(String objectName) throws Exception {
        Assert.hasText(objectName, "文件objectName不能为空");
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        Assert.notNull(sysFile, "文件数据记录不存在");

        sysFile.setInputStream(getFileStream(sysFile));

        return sysFile;
    }

    public InputStream getFileStream(SysFile sysFile) throws Exception {
        if (!fileOperator.exist(sysFile.getObjectName())) {
            log.error("文件不存在 {}", sysFile.getObjectName());
            throw new FileNotFoundException("文件不存在:" + sysFile.getObjectName());
        }

        return fileOperator.getFileStream(sysFile.getObjectName());
    }

    public InputStream getFileStreamByObjectName(String objectName) throws Exception {
        if (!fileOperator.exist(objectName)) {
            log.error("文件不存在 {}", objectName);
            throw new FileNotFoundException("文件不存在:" + objectName);
        }
        return fileOperator.getFileStream(objectName);
    }

    public void download(String objectName, HttpServletResponse response) throws Exception {
        SysFile f = this.getFileAndStream(objectName);
        String fileName = f.getOriginName();
        DownloadTool.download(fileName, f.getInputStream(), f.getSize(), response);
    }

    public File downloadToLocal(String objectName, File localFile) throws Exception {
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        fileOperator.downloadFile(sysFile.getObjectName(), localFile);
        return localFile;
    }

    public File downloadToLocalTemp(String objectName) throws Exception {
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        File tempFile = FileUtil.createTempFile("." + sysFile.getSuffix(), true);
        fileOperator.downloadFile(sysFile.getObjectName(), tempFile);

        return tempFile;
    }

    public Optional<SysFile> findById(String id) {
        return sysFileRepository.findById(id);
    }

    public SysFile findByObjectName(String objectName) {
        return sysFileRepository.findByObjectName(objectName);
    }

    private static final Pattern HTML_FILE_PATTERN = Pattern.compile(
            "file/((?:public|private)(?:/img)?/\\d{6}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\\.[a-zA-Z0-9]+)(?:\\?[\\w=&.-]*)?");

    @Transactional
    public void confirmTempFiles(Persistable<String> entity) {
        if (entity == null || CharSequenceUtil.isBlank(entity.getId())) {
            return;
        }
        String joinTable = joinTableOf(entity.getClass());
        String joinId = entity.getId();
        for (Field field : fileFields(entity.getClass())) {
            String value = StrUtil.toStringOrNull(readFieldValue(entity, field));
            if (field.getAnnotation(FileField.class).html()) {
                confirmTempFileList(joinTable, joinId, extractObjectNamesFromHtml(value));
            } else {
                confirmTempFileList(joinTable, joinId, objectNameList(value));
            }
        }
    }

    @Transactional
    public void discardTempFiles(Persistable<String> entity) {
        if (entity == null || CharSequenceUtil.isBlank(entity.getId())) {
            return;
        }
        String joinTable = joinTableOf(entity.getClass());
        String joinId = entity.getId();
        for (Field field : fileFields(entity.getClass())) {
            String value = StrUtil.toStringOrNull(readFieldValue(entity, field));
            if (field.getAnnotation(FileField.class).html()) {
                discardTempFileList(joinTable, joinId, extractObjectNamesFromHtml(value));
            } else {
                discardTempFileList(joinTable, joinId, objectNameList(value));
            }
        }
    }

    @Deprecated
    @Transactional
    public void claim(Persistable<String> entity) {
        confirmTempFiles(entity);
    }

    @Deprecated
    @Transactional
    public void unclaim(Persistable<String> entity) {
        discardTempFiles(entity);
    }

    private List<String> objectNameList(String objectName) {
        return CharSequenceUtil.isBlank(objectName) ? List.of() : List.of(objectName);
    }

    private void confirmTempFileList(String joinTable, String joinId, List<String> objectNames) {
        if (objectNames == null || objectNames.isEmpty()) {
            return;
        }
        List<String> conflicts = sysFileRepository.findByObjectNameIn(objectNames).stream()
                .filter(file -> isOwnedByOther(file, joinTable, joinId))
                .map(SysFile::getObjectName)
                .toList();
        if (!conflicts.isEmpty()) {
            throw new BusinessException("文件已被其他业务记录引用，不允许多个业务共享同一文件: " + String.join(", ", conflicts));
        }
        sysFileRepository.updateJoinRefByObjectNames(joinTable, joinId, objectNames);
    }

    private void discardTempFileList(String joinTable, String joinId, List<String> objectNames) {
        if (objectNames == null || objectNames.isEmpty()) {
            return;
        }
        List<String> owned = sysFileRepository.findByObjectNameIn(objectNames).stream()
                .filter(file -> !isOwnedByOther(file, joinTable, joinId))
                .map(SysFile::getObjectName)
                .toList();
        if (!owned.isEmpty()) {
            sysFileRepository.updateStatusByObjectNames(owned, FileStatus.PENDING_DELETE);
        }
    }

    private boolean isOwnedByOther(SysFile file, String joinTable, String joinId) {
        return CharSequenceUtil.isNotBlank(file.getJoinTable())
                && !(CharSequenceUtil.equals(joinTable, file.getJoinTable()) && CharSequenceUtil.equals(joinId, file.getJoinId()));
    }

    private List<String> extractObjectNamesFromHtml(String html) {
        if (CharSequenceUtil.isBlank(html)) {
            return List.of();
        }
        Matcher matcher = HTML_FILE_PATTERN.matcher(html);
        Set<String> objectNames = new LinkedHashSet<>();
        while (matcher.find()) {
            objectNames.add(matcher.group(1));
        }
        return new ArrayList<>(objectNames);
    }

    private static final Map<Class<?>, List<Field>> FILE_FIELDS_CACHE = new ConcurrentHashMap<>();

    private List<Field> fileFields(Class<?> entityClass) {
        return FILE_FIELDS_CACHE.computeIfAbsent(entityClass, clazz -> {
            List<Field> fields = new ArrayList<>();
            for (Class<?> c = clazz; c != null && c != Object.class; c = c.getSuperclass()) {
                for (Field field : c.getDeclaredFields()) {
                    if (field.isAnnotationPresent(FileField.class)) {
                        fields.add(field);
                    }
                }
            }
            return fields;
        });
    }

    private Object readFieldValue(Object entity, Field field) {
        try {
            ReflectionUtils.makeAccessible(field);
            return ReflectionUtils.getField(field, entity);
        } catch (Exception e) {
            log.warn("读取 @FileField 字段失败: {}.{}", entity.getClass().getSimpleName(), field.getName(), e);
            return null;
        }
    }

    private String joinTableOf(Class<?> entityClass) {
        Table table = entityClass.getAnnotation(Table.class);
        if (table != null && CharSequenceUtil.isNotBlank(table.name())) {
            return table.name();
        }
        return CharSequenceUtil.toUnderlineCase(entityClass.getSimpleName());
    }

    public List<SysFileFolderNode> getFolderTree() {
        return buildFolderTree(sysFileRepository.findAllObjectNames());
    }

    static List<SysFileFolderNode> buildFolderTree(List<String> objectNames) {
        Map<String, SysFileFolderNode> nodeMap = new LinkedHashMap<>();
        Map<String, SysFileFolderNode> parentMap = new HashMap<>();
        if (objectNames != null) {
            for (String objectName : objectNames) {
                if (CharSequenceUtil.isBlank(objectName)) {
                    continue;
                }
                String normalized = objectName.replace('\\', '/');
                int slash = normalized.lastIndexOf('/');
                if (slash <= 0) {
                    continue;
                }
                SysFileFolderNode parent = null;
                StringBuilder path = new StringBuilder();
                for (String segment : normalized.substring(0, slash).split("/")) {
                    if (CharSequenceUtil.isBlank(segment)) {
                        continue;
                    }
                    if (path.length() > 0) {
                        path.append('/');
                    }
                    path.append(segment);
                    String key = path.toString();
                    SysFileFolderNode node = nodeMap.get(key);
                    if (node == null) {
                        node = new SysFileFolderNode(key, folderTitle(segment));
                        nodeMap.put(key, node);
                        parentMap.put(key, parent);
                        if (parent != null) {
                            parent.getChildren().add(node);
                        }
                    }
                    node.setCount(node.getCount() + 1);
                    parent = node;
                }
            }
        }

        List<SysFileFolderNode> roots = new ArrayList<>();
        for (Map.Entry<String, SysFileFolderNode> entry : nodeMap.entrySet()) {
            if (parentMap.get(entry.getKey()) == null) {
                roots.add(entry.getValue());
            }
        }
        sortFolderTree(roots);
        return roots;
    }

    private static void sortFolderTree(List<SysFileFolderNode> nodes) {
        nodes.sort(Comparator
                .comparingInt((SysFileFolderNode node) -> folderOrder(node.getKey()))
                .thenComparing(SysFileFolderNode::getKey));
        for (SysFileFolderNode node : nodes) {
            sortFolderTree(node.getChildren());
        }
    }

    private static int folderOrder(String key) {
        return switch (key) {
            case SysFileConstants.PUBLIC_PREFIX -> 0;
            case SysFileConstants.PRIVATE_PREFIX -> 1;
            default -> 2;
        };
    }

    private static String folderTitle(String segment) {
        return switch (segment) {
            case SysFileConstants.PUBLIC_PREFIX -> "公共文件";
            case SysFileConstants.PRIVATE_PREFIX -> "私有文件";
            case SysFileConstants.IMAGE_DIR -> "图片";
            default -> formatMonthSegment(segment);
        };
    }

    private static String formatMonthSegment(String segment) {
        if (segment.length() == 6 && segment.chars().allMatch(Character::isDigit)) {
            return segment.substring(0, 4) + "年" + segment.substring(4) + "月";
        }
        return segment;
    }

    public Page<SysFile> findAll(Specification<SysFile> q, Pageable pageable) {
        Page<SysFile> page = sysFileRepository.findAll(q, pageable);
        for (SysFile file : page.getContent()) {
            file.setCreateUserLabel(sysUserService.getNameById(file.getCreateUser()));
        }
        return page;
    }

    public boolean isFileExist(String objectName) {
        if (CharSequenceUtil.isEmpty(objectName)) {
            return false;
        }
        SysFile file = sysFileRepository.findByObjectName(objectName);
        if (file == null) {
            return false;
        }

        return fileOperator.exist(file.getObjectName());
    }

    public boolean isPhysicalFileExist(String objectName) {
        return CharSequenceUtil.isNotEmpty(objectName) && fileOperator.exist(objectName);
    }

    private static boolean isBlockedMagicType(String magicType) {
        return Set.of("exe", "dll", "bat", "com", "msi", "scr", "pif", "reg", "vbs", "sh", "js")
                .contains(magicType);
    }

    private String genObjectName(String id, String suffix, boolean isPublic) {
        return genObjectName(id, suffix, isPublic, false);
    }

    private String genObjectName(String id, String suffix, boolean isPublic, boolean image) {
        String prefix = isPublic ? SysFileConstants.PUBLIC_PREFIX : SysFileConstants.PRIVATE_PREFIX;
        String yyyyMM = DateUtil.format(LocalDateTime.now(ZoneId.systemDefault()), "yyyyMM");
        String dir = prefix + "/" + yyyyMM;
        if (image) {
            dir = prefix + "/" + SysFileConstants.IMAGE_DIR + "/" + yyyyMM;
        }
        return dir + "/" + id + "." + suffix;
    }

    @Transactional
    public Map<String, Object> prepareDirectUpload(String originalFilename, Long size, Boolean isPublic, String contentType) {
        Assert.hasText(originalFilename, "文件名不能为空");
        boolean pub = !Boolean.FALSE.equals(isPublic);
        String suffix = validateSuffixByName(originalFilename);
        String resolvedContentType = resolveContentType(suffix);

        if (!fileOperator.supportsDirectUpload()) {
            Map<String, Object> r = new LinkedHashMap<>();
            r.put("supported", false);
            return r;
        }

        if (size != null) {
            if (size < 0) {
                throw new BusinessException("文件大小不合法");
            }
            assertDirectUploadSize(size);
        }

        String id = IdTool.uuidV7();
        String objectName = genObjectName(id, suffix, pub);

        SysFile sysFile = new SysFile();
        sysFile.setOriginName(originalFilename);
        sysFile.setSuffix(suffix);
        sysFile.setSize(size);
        sysFile.setObjectName(objectName);
        if (CharSequenceUtil.isNotBlank(resolvedContentType)) {
            sysFile.setMimeType(resolvedContentType);
        }
        sysFile = sysFileRepository.save(sysFile);

        long sz = size == null ? 0 : size;
        long multipartThreshold = 8L * 1024 * 1024;
        Duration ttl = Duration.ofMinutes(30);

        Map<String, Object> r = new LinkedHashMap<>();
        r.put("supported", true);
        r.put("objectName", objectName);
        r.put("name", sysFile.getOriginName());
        r.put("location", getPreviewUrl(objectName));
        r.put("expiresAt", java.time.Instant.now().plus(ttl).toString());

        if (sz >= multipartThreshold) {
            String uploadId = fileOperator.initMultipartUpload(objectName, resolvedContentType);
            sysFile.setExtra1(uploadId);
            sysFile.setExtra2("DIRECT_MULTIPART");
            sysFileRepository.save(sysFile);
            r.put("mode", "multipart");
            r.put("uploadId", uploadId);
            r.put("partSize", 5L * 1024 * 1024);
        } else {
            DirectUploadInfo info = fileOperator.presignPut(objectName, resolvedContentType, ttl);
            r.put("mode", "put");
            r.put("uploadUrl", info.getUrl());
            r.put("method", info.getMethod() == null ? "PUT" : info.getMethod());
            r.put("headers", info.getHeaders() == null ? Map.of() : info.getHeaders());
            if (info.getExpiresAt() != null) {
                r.put("expiresAt", info.getExpiresAt().toString());
            }
        }
        return r;
    }

    public Map<String, Object> presignDirectUploadPart(String objectName, String uploadId, int partNumber) {
        Assert.hasText(objectName, "objectName不能为空");
        Assert.hasText(uploadId, "uploadId不能为空");
        Assert.state(partNumber > 0, "partNumber必须大于0");
        SysFile sysFile = requireDirectUploadFile(objectName, uploadId);
        Duration ttl = Duration.ofMinutes(30);
        UploadPartInfo info = fileOperator.presignUploadPart(sysFile.getObjectName(), uploadId, partNumber, ttl);
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("partNumber", info.getPartNumber());
        r.put("uploadUrl", info.getUrl());
        r.put("method", info.getMethod() == null ? "PUT" : info.getMethod());
        r.put("headers", info.getHeaders() == null ? Map.of() : info.getHeaders());
        if (info.getExpiresAt() != null) {
            r.put("expiresAt", info.getExpiresAt().toString());
        }
        return r;
    }

    @Transactional
    public Map<String, Object> completeDirectMultipartUpload(String objectName, String uploadId, List<CompletedUploadPart> parts) {
        Assert.hasText(objectName, "objectName不能为空");
        Assert.hasText(uploadId, "uploadId不能为空");
        Assert.notEmpty(parts, "分片信息不能为空");
        SysFile sysFile = requireDirectUploadFile(objectName, uploadId);
        List<CompletedUploadPart> sorted = new ArrayList<>(parts);
        sorted.sort(Comparator.comparingInt(CompletedUploadPart::getPartNumber));
        fileOperator.completeMultipartUpload(sysFile.getObjectName(), uploadId, sorted);

        ObjectMetadata meta = fileOperator.headObject(sysFile.getObjectName());
        if (meta == null || !meta.isExists()) {
            throw new BusinessException("直传文件校验失败：对象不存在");
        }
        long actualSize = meta.getContentLength();
        if (actualSize > maxDirectUploadBytes()) {
            deleteDirectPhysicalQuietly(sysFile);
            throw new BusinessException("上传文件过大，请压缩后再试");
        }
        if (actualSize > 0) {
            sysFile.setSize(actualSize);
        }
        if (CharSequenceUtil.isBlank(sysFile.getMimeType())) {
            String resolvedContentType = resolveContentType(sysFile.getSuffix());
            if (CharSequenceUtil.isNotBlank(resolvedContentType)) {
                sysFile.setMimeType(resolvedContentType);
            }
        }
        sysFile.setExtra1(null);
        sysFile.setExtra2(null);
        sysFileRepository.save(sysFile);

        Map<String, Object> r = new LinkedHashMap<>();
        r.put("objectName", sysFile.getObjectName());
        r.put("name", sysFile.getOriginName());
        r.put("location", getPreviewUrl(sysFile.getObjectName()));
        return r;
    }

    @Transactional
    public void abortDirectMultipartUpload(String objectName, String uploadId) {
        Assert.hasText(objectName, "objectName不能为空");
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        if (sysFile == null) {
            return;
        }
        assertDirectUploadOwner(sysFile);
        // 若提供了 uploadId 则校验匹配，避免误操作
        if (CharSequenceUtil.isNotBlank(uploadId) && CharSequenceUtil.isNotBlank(sysFile.getExtra1())
                && !uploadId.equals(sysFile.getExtra1())) {
            throw new BusinessException("uploadId不匹配");
        }
        String uid = CharSequenceUtil.isNotBlank(uploadId) ? uploadId : sysFile.getExtra1();
        if (CharSequenceUtil.isNotBlank(uid)) {
            try {
                fileOperator.abortMultipartUpload(objectName, uid);
            } catch (Exception e) {
                log.warn("终止分片直传失败(忽略): objectName={}, uploadId={}, error={}", objectName, uid, e.getMessage());
            }
        }
        sysFile.setStatus(FileStatus.PENDING_DELETE);
        sysFile.setExtra1(null);
        sysFile.setExtra2(null);
        sysFileRepository.save(sysFile);
    }

    @Transactional
    public Map<String, Object> completeDirectUpload(String objectName) {
        Assert.hasText(objectName, "objectName不能为空");
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        Assert.notNull(sysFile, "文件记录不存在");
        assertDirectUploadOwner(sysFile);
        ObjectMetadata meta = fileOperator.headObject(objectName);
        if (meta == null || !meta.isExists()) {
            throw new BusinessException("直传文件校验失败：对象不存在");
        }
        long actualSize = meta.getContentLength();
        if (actualSize > maxDirectUploadBytes()) {
            deleteDirectPhysicalQuietly(sysFile);
            throw new BusinessException("上传文件过大，请压缩后再试");
        }
        if (actualSize > 0) {
            sysFile.setSize(actualSize);
        }
        if (CharSequenceUtil.isBlank(sysFile.getMimeType())) {
            String resolvedContentType = resolveContentType(sysFile.getSuffix());
            if (CharSequenceUtil.isNotBlank(resolvedContentType)) {
                sysFile.setMimeType(resolvedContentType);
            }
        }
        sysFileRepository.save(sysFile);

        Map<String, Object> r = new LinkedHashMap<>();
        r.put("objectName", sysFile.getObjectName());
        r.put("name", sysFile.getOriginName());
        r.put("location", getPreviewUrl(sysFile.getObjectName()));
        return r;
    }

    private SysFile requireDirectUploadFile(String objectName, String uploadId) {
        SysFile sysFile = sysFileRepository.findByObjectName(objectName);
        Assert.notNull(sysFile, "文件记录不存在");
        assertDirectUploadOwner(sysFile);
        if (CharSequenceUtil.isNotBlank(uploadId)) {
            Assert.state(uploadId.equals(sysFile.getExtra1()), "uploadId不匹配");
        }
        return sysFile;
    }

    private long maxDirectUploadBytes() {
        try {
            return DataSize.parse(maxUploadSize).toBytes();
        } catch (Exception e) {
            return 20L * 1024 * 1024;
        }
    }

    private void assertDirectUploadSize(long size) {
        if (size > maxDirectUploadBytes()) {
            throw new BusinessException("上传文件过大，请压缩后再试");
        }
    }

    private void assertDirectUploadOwner(SysFile sysFile) {
        String currentUserId = LoginTool.getUserId();
        if (CharSequenceUtil.isNotBlank(currentUserId)
                && CharSequenceUtil.isNotBlank(sysFile.getCreateUser())
                && !currentUserId.equals(sysFile.getCreateUser())) {
            throw new BusinessException("无权操作该文件");
        }
    }

    private void deleteDirectPhysicalQuietly(SysFile sysFile) {
        try {
            fileOperator.delete(sysFile.getObjectName());
        } catch (Exception e) {
            log.warn("清理超限直传对象失败: objectName={}, error={}", sysFile.getObjectName(), e.getMessage());
        }
    }

    private String resolveContentType(String suffix) {
        return MediaTypeFactory.getMediaType("." + suffix).map(MediaType::toString).orElse(null);
    }
}
