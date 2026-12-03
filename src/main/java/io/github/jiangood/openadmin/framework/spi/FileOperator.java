package io.github.jiangood.openadmin.framework.spi;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.time.Duration;
import java.util.List;

public interface FileOperator {
    void save(String key, InputStream inputStream) throws IOException;

    void saveFile(String key, File file) throws IOException;

    InputStream getFileStream(String key) throws IOException;

    void downloadFile(String key, File target) throws IOException;

    void delete(String key) throws IOException;

    boolean exist(String key);

    default Object getClient() {
        throw new UnsupportedOperationException();
    }

    default boolean supportsPresignedGet() {
        return false;
    }

    default String presignGetUrl(String key, Duration ttl) {
        throw new UnsupportedOperationException("不支持直链下载");
    }

    default boolean supportsDirectUpload() {
        return false;
    }

    default DirectUploadInfo presignPut(String key, String contentType, Duration ttl) {
        throw new UnsupportedOperationException("不支持直传上传");
    }

    default String initMultipartUpload(String key, String contentType) {
        throw new UnsupportedOperationException("不支持分片直传");
    }

    default UploadPartInfo presignUploadPart(String key, String uploadId, int partNumber, Duration ttl) {
        throw new UnsupportedOperationException("不支持分片直传");
    }

    default void completeMultipartUpload(String key, String uploadId, List<CompletedUploadPart> parts) {
        throw new UnsupportedOperationException("不支持分片直传");
    }

    default void abortMultipartUpload(String key, String uploadId) {
        throw new UnsupportedOperationException("不支持分片直传");
    }

    default ObjectMetadata headObject(String key) {
        ObjectMetadata meta = new ObjectMetadata();
        meta.setExists(exist(key));
        return meta;
    }
}
