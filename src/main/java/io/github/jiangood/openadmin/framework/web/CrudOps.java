package io.github.jiangood.openadmin.framework.web;

import io.github.jiangood.openadmin.framework.data.BaseService;
import io.github.jiangood.openadmin.framework.data.specification.Spec;
import io.github.jiangood.openadmin.util.BusinessException;
import io.github.jiangood.openadmin.util.dto.AjaxResult;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Persistable;
import org.springframework.util.StringUtils;

import java.util.Collection;
import java.util.Optional;
import java.util.function.Supplier;
import java.util.function.UnaryOperator;

public final class CrudOps {
    public static final String MSG_ID_REQUIRED = "id不能为空";
    public static final String MSG_NO_FIELDS = "没有提交任何字段";
    public static final String MSG_RECORD_NOT_FOUND = "记录不存在";

    private CrudOps() {
    }

    public static AjaxResult info(Optional<?> found, String notFoundMsg) {
        Optional<?> value = found == null ? Optional.empty() : found;
        return value.<AjaxResult>map(data -> AjaxResult.ok().data(data))
                .orElseGet(() -> AjaxResult.err(defaultNotFound(notFoundMsg)));
    }

    public static <T extends Persistable<String>> AjaxResult page(BaseService<T> service,
                                                                  Pageable pageable,
                                                                  UnaryOperator<Spec<T>> customizer) {
        Spec<T> spec = service.spec();
        if (customizer != null) {
            spec = customizer.apply(spec);
        }
        return AjaxResult.ok().data(service.findAll(spec, pageable));
    }

    public static AjaxResult created() {
        return AjaxResult.ok().msg("创建成功");
    }

    public static AjaxResult created(Object saved) {
        return created().data(saved);
    }

    public static AjaxResult updated() {
        return AjaxResult.ok().msg("更新成功");
    }

    public static AjaxResult deleted() {
        return AjaxResult.ok().msg("删除成功");
    }

    public static <T> T requireUpdate(String id,
                                      Collection<String> declaredFields,
                                      Supplier<Optional<T>> existingSupplier,
                                      String notFoundMsg) {
        if (!StringUtils.hasText(id)) {
            throw new BusinessException(MSG_ID_REQUIRED);
        }
        if (declaredFields == null || declaredFields.stream().noneMatch(StringUtils::hasText)) {
            throw new BusinessException(MSG_NO_FIELDS);
        }
        return found(existingSupplier).orElseThrow(() -> new BusinessException(defaultNotFound(notFoundMsg)));
    }

    public static <T> T requireUpdate(String id,
                                      Collection<String> declaredFields,
                                      Optional<T> existing,
                                      String notFoundMsg) {
        return requireUpdate(id, declaredFields, () -> existing, notFoundMsg);
    }

    public static <T> T requireDelete(Optional<T> existing, String notFoundMsg) {
        return requireDelete(() -> existing, notFoundMsg);
    }

    public static <T> T requireDelete(Supplier<Optional<T>> existingSupplier, String notFoundMsg) {
        return found(existingSupplier).orElseThrow(() -> new BusinessException(defaultNotFound(notFoundMsg)));
    }

    private static <T> Optional<T> found(Supplier<Optional<T>> supplier) {
        if (supplier == null) {
            return Optional.empty();
        }
        Optional<T> existing = supplier.get();
        return existing == null ? Optional.empty() : existing;
    }

    private static String defaultNotFound(String notFoundMsg) {
        return StringUtils.hasText(notFoundMsg) ? notFoundMsg : MSG_RECORD_NOT_FOUND;
    }
}
