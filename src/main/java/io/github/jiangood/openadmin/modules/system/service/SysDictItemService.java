package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.framework.data.BaseService;
import io.github.jiangood.openadmin.modules.system.entity.SysDictItem;
import io.github.jiangood.openadmin.modules.system.repository.SysDictItemRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysDictTypeRepository;
import io.github.jiangood.openadmin.util.BusinessException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.Objects;
import java.util.Optional;

@RequiredArgsConstructor
@Service
public class SysDictItemService extends BaseService<SysDictItem> {
    private final SysDictItemRepository dictItemRepository;
    private final SysDictTypeRepository dictTypeRepository;

    @Transactional
    public SysDictItem save(SysDictItem input) {
        String typeCode = normalize(input.getTypeCode());
        String code = normalize(input.getCode());
        String label = normalize(input.getLabel());
        if (typeCode == null) {
            throw new BusinessException("类型编码不能为空");
        }
        if (code == null) {
            throw new BusinessException("编码不能为空");
        }
        if (label == null) {
            throw new BusinessException("文本不能为空");
        }
        if (dictTypeRepository.findByTypeCode(typeCode).isEmpty()) {
            throw new BusinessException("字典类型不存在");
        }
        Optional<SysDictItem> existing = dictItemRepository.findByTypeCodeAndCode(typeCode, code);
        if (existing.isPresent() && !Objects.equals(existing.get().getId(), input.getId())) {
            throw new BusinessException("字典项已存在");
        }
        input.setTypeCode(typeCode);
        input.setCode(code);
        input.setLabel(label);
        if (input.isNew()) {
            return repository.save(input);
        }

        SysDictItem db = repository.findById(input.getId()).orElse(null);
        if (db == null) {
            throw new IllegalArgumentException("字典项不存在");
        }
        db.setTypeCode(typeCode);
        db.setCode(code);
        db.setLabel(label);
        db.setColor(input.getColor());
        db.setSeq(input.getSeq());
        return db;
    }

    private static String normalize(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
