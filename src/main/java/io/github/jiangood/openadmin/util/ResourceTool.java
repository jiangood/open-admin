package io.github.jiangood.openadmin.util;

import io.github.jiangood.openadmin.OpenAdminConfiguration;
import lombok.SneakyThrows;
import lombok.extern.slf4j.Slf4j;
import org.apache.commons.io.IOUtils;
import org.springframework.core.io.ClassPathResource;
import org.springframework.core.io.FileSystemResource;
import org.springframework.core.io.Resource;
import org.springframework.core.io.UrlResource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

@Slf4j
public class ResourceTool {
    @SneakyThrows
    public static Resource[] findAll(String path) {
        String classPath = "classpath*:" + path;

        PathMatchingResourcePatternResolver resolver = new PathMatchingResourcePatternResolver();
        return resolver.getResources(classPath);
    }

    @SneakyThrows
    public static String[] readAllUtf8(String classPath) {
        Resource[] resources = findAll(classPath);
        sort(resources);
        String[] arr = new String[resources.length];
        for (int i = 0; i < resources.length; i++) {
            Resource r = resources[i];
            InputStream is = r.getInputStream();

            String body = IOUtils.toString(is, StandardCharsets.UTF_8);
            arr[i] = body;
            IOUtils.closeQuietly(is);
        }

        return arr;
    }

    public static String readUtf8(String classPath) {
        try {
            Resource resource = findOne(classPath);
            return IOUtils.toString(resource.getInputStream(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            return null;
        }
    }

    public static Resource[] sort(Resource[] resources) throws IOException {
        log.debug("before sort ---------------------------------");
        for (Resource resource : resources) {
            log.debug("{}", resource);
        }
        Arrays.sort(resources, (r1, r2) -> {
            int o1 = getTypeOrder(r1);
            int o2 = getTypeOrder(r2);
            if (o1 != o2) {
                return o1 - o2;
            }

            String f1 = r1.getFilename();
            String f2 = r2.getFilename();
            return f1.compareTo(f2);
        });

        log.debug("after sort -----------------------");
        for (Resource resource : resources) {
            log.debug("{}", resource);
        }
        return resources;
    }

    private static int getTypeOrder(Resource r) {
        if (r instanceof FileSystemResource) {
            return 9;
        }

        if (r instanceof UrlResource ur) {
            String[] orders = {
                    "/org/springframework/",
                    OpenAdminConfiguration.class.getPackageName().replace(".", "/"),
            };
            for (int i = 0; i < orders.length; i++) {
                String order = orders[i];
                if (ur.getDescription().contains(order)) {
                    return i;
                }
            }
        }

        return -1;
    }

    public static void main(String[] args) throws IOException {
        Resource[] resources = findAll("*.txt");
        sort(resources);
    }

    public static Resource findOne(String path) {
        return new ClassPathResource(path);
    }
}
