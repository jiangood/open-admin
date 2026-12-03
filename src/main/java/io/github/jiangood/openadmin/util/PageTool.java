package io.github.jiangood.openadmin.util;

import io.github.jiangood.openadmin.framework.data.PageExt;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.BiConsumer;
import java.util.function.Function;

public class PageTool {
    private PageTool() {
    }

    public static <T> Page<Map<String, Object>> convertMap(Page<T> page, BiConsumer<T,Map<String,Object>> converter) {
        return convert(page, bean -> {
            Map<String,Object> map = new LinkedHashMap<>();
            converter.accept(bean,map);
            return map;
        });
    }

    public static <T, R> Page<R> convert(Page<T> page, Function<T, R> converter) {
        List<R> resultList = page.getContent()
                .stream()
                .map(converter)
                .toList();
        return new PageImpl<>(resultList, page.getPageable(), page.getTotalElements());
    }

    public static <T> Page<T> addSummary(Page<T> page, String summary) {
        return addExtraData(page, "summary", summary);
    }

    public static <T> Page<T> addExtraData(Page<T> page, Map<String, Object> extraData) {
        PageExt<T> ext = getExt(page);
        ext.setExtData(extraData);
        return ext;
    }

    public static <T> Page<T> addExtraData(Page<T> page, String key, Object value) {
        PageExt<T> ext = page instanceof PageExt<T> pageExt ? pageExt : PageExt.of(page);
        ext.putExtData(key, value);
        return ext;
    }

    public static <T> PageExt<T> getExt(Page<T> page) {
        return page instanceof PageExt<T> pageExt ? pageExt : PageExt.of(page);
    }
}
