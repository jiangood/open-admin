package io.github.jiangood.openadmin.util;

import java.io.InputStream;
import java.net.URI;
import java.net.URL;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Enumeration;
import java.util.Map;
import java.util.Optional;
import java.util.Properties;
import java.util.concurrent.locks.ReentrantLock;
import java.util.jar.JarEntry;
import java.util.jar.JarFile;
import java.util.jar.Manifest;
import java.util.stream.Stream;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;
import org.w3c.dom.Element;

public final class VersionTool {
    private static final String FRAMEWORK_POM_PROPERTIES =
            "META-INF/maven/io.github.jiangood/open-admin/pom.properties";

    private static final ReentrantLock LOCK = new ReentrantLock();
    private static String frameworkVersion;
    private static String applicationVersion;

    private VersionTool() {
    }

    public static String getFrameworkVersion() {
        if (frameworkVersion == null) {
            LOCK.lock();
            try {
                if (frameworkVersion == null) {
                    frameworkVersion = resolveFrameworkVersion();
                }
            } finally {
                LOCK.unlock();
            }
        }
        return frameworkVersion;
    }

    public static String getApplicationVersion() {
        if (applicationVersion == null) {
            LOCK.lock();
            try {
                if (applicationVersion == null) {
                    applicationVersion = resolveApplicationVersion();
                }
            } finally {
                LOCK.unlock();
            }
        }
        return applicationVersion;
    }

    private static String resolveFrameworkVersion() {
        String v = readPomPropertiesFromClasspath(FRAMEWORK_POM_PROPERTIES);
        if (v != null) {
            return v;
        }
        Package pkg = VersionTool.class.getPackage();
        if (pkg != null && pkg.getImplementationVersion() != null) {
            return pkg.getImplementationVersion();
        }
        // 开发模式兜底：框架以 classes 目录运行（未打包），向上找 pom.xml
        return readPomVersionFromDir(codeSourceDir(VersionTool.class));
    }

    private static String resolveApplicationVersion() {
        String cmd = System.getProperty("sun.java.command");
        if (cmd != null && !cmd.isBlank()) {
            String first = cmd.trim().split("\\s+")[0];
            if (first.endsWith(".jar")) {
                Path jarPath = Path.of(first);
                if (Files.isRegularFile(jarPath)) {
                    String v = readVersionFromJar(jarPath, "");
                    if (v != null) {
                        return v;
                    }
                }
            }
        }
        Class<?> mainClass = findMainClass();
        if (mainClass == null) {
            return null;
        }
        URL loc = codeSourceUrl(mainClass);
        if (loc == null) {
            return null;
        }
        String url = loc.toString();
        if (url.startsWith("file:")) {
            Path path = codeSourceDir(mainClass);
            if (path != null && Files.isDirectory(path)) {
                return readVersionFromDir(path);
            }
            if (path != null && Files.isRegularFile(path)) {
                return readVersionFromJar(path, "");
            }
            return null;
        }
        SourceParts parts = parseSourceUrl(url);
        Path jarPath = toLocalPath(parts.filePart());
        if (jarPath == null || !Files.isRegularFile(jarPath)) {
            return null;
        }
        return readVersionFromJar(jarPath, parts.innerPrefix());
    }

    private record SourceParts(String filePart, String innerPrefix) {
    }

    private static SourceParts parseSourceUrl(String url) {
        String rest = url.startsWith("jar:") ? url.substring(4) : url;
        int i = rest.indexOf('!');
        if (i < 0) {
            return new SourceParts(rest, "");
        }
        String tail = rest.substring(i + 1);
        int j = tail.indexOf('!');
        return new SourceParts(rest.substring(0, i), j >= 0 ? tail.substring(0, j) : "");
    }

    private static Path toLocalPath(String filePart) {
        try {
            if (filePart.startsWith("nested:")) {
                filePart = "file:" + filePart.substring("nested:".length());
            }
            if (filePart.startsWith("file:")) {
                return Path.of(URI.create(filePart));
            }
            return Path.of(filePart);
        } catch (Exception e) {
            return null;
        }
    }

    private static Class<?> findMainClass() {
        String cmd = System.getProperty("sun.java.command");
        if (cmd != null && !cmd.isBlank()) {
            String first = cmd.trim().split("\\s+")[0];
            if (!first.endsWith(".jar")) {
                try {
                    return Class.forName(first, false, VersionTool.class.getClassLoader());
                } catch (Throwable ignored) {
                }
            }
        }
        for (Map.Entry<Thread, StackTraceElement[]> e : Thread.getAllStackTraces().entrySet()) {
            if (!"main".equals(e.getKey().getName())) {
                continue;
            }
            StackTraceElement[] frames = e.getValue();
            for (int i = frames.length - 1; i >= 0; i--) {
                if (isNoiseFrame(frames[i].getClassName())) {
                    continue;
                }
                try {
                    return Class.forName(frames[i].getClassName(), false, VersionTool.class.getClassLoader());
                } catch (Throwable ignored) {
                    continue;
                }
            }
        }
        return null;
    }

    private static boolean isNoiseFrame(String className) {
        return className.startsWith("java.")
                || className.startsWith("javax.")
                || className.startsWith("jdk.")
                || className.startsWith("sun.")
                || className.startsWith("org.springframework.boot.loader.")
                || className.contains("$Lambda");
    }

    private static URL codeSourceUrl(Class<?> c) {
        try {
            return c.getProtectionDomain().getCodeSource().getLocation();
        } catch (Throwable e) {
            return null;
        }
    }

    private static Path codeSourceDir(Class<?> c) {
        URL loc = codeSourceUrl(c);
        if (loc == null || !"file".equals(loc.getProtocol())) {
            return null;
        }
        try {
            return Path.of(loc.toURI());
        } catch (Exception e) {
            return null;
        }
    }

    private static String readVersionFromJar(Path jarPath, String innerPrefix) {
        try (JarFile jar = new JarFile(jarPath.toFile())) {
            String base = innerPrefix.isBlank() ? "" : innerPrefix.endsWith("/") ? innerPrefix : innerPrefix + "/";
            String want = base + "META-INF/maven/";
            // BOOT-INF/classes 下），因此优先匹配指定前缀，否则回退到任意位置的描述符
            String fallback = null;
            Enumeration<JarEntry> en = jar.entries();
            while (en.hasMoreElements()) {
                JarEntry entry = en.nextElement();
                String name = entry.getName();
                if (!name.endsWith("/pom.properties") || !name.contains("META-INF/maven/")) {
                    continue;
                }
                String v;
                try (InputStream in = jar.getInputStream(entry)) {
                    Properties p = new Properties();
                    p.load(in);
                    v = p.getProperty("version");
                }
                if (v != null) {
                    if (name.startsWith(want)) {
                        return v;
                    }
                    if (fallback == null) {
                        fallback = v;
                    }
                }
            }
            if (fallback != null) {
                return fallback;
            }
            Manifest mf = jar.getManifest();
            if (mf != null) {
                return mf.getMainAttributes().getValue("Implementation-Version");
            }
        } catch (Exception ignored) {
        }
        return null;
    }

    private static String readVersionFromDir(Path dir) {
        if (dir == null) {
            return null;
        }
        Path meta = dir.resolve("META-INF/maven");
        if (Files.isDirectory(meta)) {
            try (Stream<Path> s = Files.walk(meta, 4)) {
                Optional<Path> hit = s
                        .filter(p -> p.getFileName().toString().equals("pom.properties"))
                        .findFirst();
                if (hit.isPresent()) {
                    String v = readProperties(hit.get()).getProperty("version");
                    if (v != null) {
                        return v;
                    }
                }
            } catch (Exception ignored) {
            }
        }
        return readPomVersionFromDir(dir);
    }

    private static String readPomVersionFromDir(Path dir) {
        if (dir == null) {
            return null;
        }
        Path p = dir;
        for (int i = 0; i < 8 && p != null; i++, p = p.getParent()) {
            Path pom = p.resolve("pom.xml");
            if (Files.isRegularFile(pom)) {
                String v = parsePomVersion(pom);
                if (v != null) {
                    return v;
                }
            }
        }
        return null;
    }

    private static String parsePomVersion(Path pom) {
        try {
            DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
            f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            Document doc = f.newDocumentBuilder().parse(pom.toFile());
            Element root = doc.getDocumentElement();
            String v = directChildText(root, "version");
            if (v == null) {
                Element parent = directChild(root, "parent");
                if (parent != null) {
                    v = directChildText(parent, "version");
                }
            }
            if (v == null) {
                return null;
            }
            if (v.startsWith("${") && v.endsWith("}")) {
                String key = v.substring(2, v.length() - 1);
                Element props = directChild(root, "properties");
                String resolved = props == null ? null : directChildText(props, key);
                return resolved == null ? null : resolved.trim();
            }
            return v.trim();
        } catch (Exception ignored) {
            return null;
        }
    }

    private static Element directChild(Element parent, String name) {
        var nodes = parent.getChildNodes();
        for (int i = 0; i < nodes.getLength(); i++) {
            if (nodes.item(i) instanceof Element el && el.getTagName().equals(name)) {
                return el;
            }
        }
        return null;
    }

    private static String directChildText(Element parent, String name) {
        Element el = directChild(parent, name);
        return el == null ? null : el.getTextContent();
    }

    private static String readPomPropertiesFromClasspath(String path) {
        try (InputStream in = VersionTool.class.getClassLoader().getResourceAsStream(path)) {
            if (in == null) {
                return null;
            }
            Properties p = new Properties();
            p.load(in);
            return p.getProperty("version");
        } catch (Exception e) {
            return null;
        }
    }

    private static Properties readProperties(Path file) {
        Properties p = new Properties();
        try (InputStream in = Files.newInputStream(file)) {
            p.load(in);
        } catch (Exception ignored) {
        }
        return p;
    }
}
