package io.github.jiangood.openadmin.util;

import cn.hutool.core.text.CharSequenceUtil;

import java.util.LinkedHashMap;
import java.util.Map;

public class URLTool {
    private URLTool() {
    }

    public static String removeQueryString(String url) {
        return CharSequenceUtil.subBefore(url, '?', true);
    }

    public static Map<String, String> getParams(String url) {
        Map<String, String> map = new LinkedHashMap<>();
        if (CharSequenceUtil.isEmpty(url)) {
            return map;
        }
        if (url.contains("?")) {
            url = CharSequenceUtil.subAfter(url, '?', true);
        } else if (!url.contains("&")) {
            return map;
        }

        String[] ps = url.split("&");
        for (String p : ps) {
            String[] arr = p.split("=", 2);
            if (arr.length == 2) {
                map.put(arr[0], arr[1]);
            } else if (arr.length == 1 && !arr[0].isEmpty()) {
                map.put(arr[0], "");
            }
        }

        return map;
    }

    public static String getParam(String url, String key) {
        return getParams(url).get(key);
    }

    public static String appendParam(String url, String key, Object value) {
        char join = url.contains("?") ? '&' : '?';

        return url + join + key + "=" + value;
    }

    public static String appendPath(String url, String path) {
        if (url.contains("?")) {
            String[] arr = CharSequenceUtil.splitToArray(url, '?');
            return arr[0] + path + "?" + arr[1];
        }

        return url + path;
    }

    public static String getBaseUrl(String url) {
        int i = getBaseUrlEndIndex(url);
        return url.substring(0, i);
    }

    public static int getBaseUrlEndIndex(String url) {
        int pi = url.indexOf("//");
        int ei = pi >= 0 ? url.indexOf("/", pi + 2) : url.indexOf("/");
        if (ei > 0) {
            return ei;
        }
        int paramIndex = url.indexOf("?");
        if (paramIndex > 0) {
            return paramIndex;
        }
        return url.length();
    }

    public static boolean hasBaseUrl(String url) {
        return url.startsWith("https://") || url.startsWith("http://") || url.startsWith("//") || url.startsWith("ws://");
    }

    public static String getPath(String url) {
        int i = getBaseUrlEndIndex(url);

        return url.substring(i);
    }
}
