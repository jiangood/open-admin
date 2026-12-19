package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.framework.data.BaseService;
import io.github.jiangood.openadmin.framework.data.specification.Spec;
import io.github.jiangood.openadmin.modules.system.entity.SysDictItem;
import io.github.jiangood.openadmin.modules.system.entity.SysDictType;
import io.github.jiangood.openadmin.modules.system.repository.SysDictItemRepository;
import io.github.jiangood.openadmin.modules.system.repository.SysDictTypeRepository;
import io.github.jiangood.openadmin.util.BusinessException;
import io.github.jiangood.openadmin.util.tree.TreeTool;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Objects;

@RequiredArgsConstructor
@Service
public class SysDictTypeService extends BaseService<SysDictType> {
    private final SysDictItemRepository itemRepository;

    public List<SysDictType> getTypeTree() {
        List<SysDictType> all = repository.findAll(Sort.by(SysDictType.Fields.seq));
        return TreeTool.buildTree(all, SysDictType::getId, SysDictType::getPid,
                SysDictType::getChildren, SysDictType::setChildren);
    }

    @Transactional
    public void deleteCascade(String id) {
        SysDictType type = repository.findById(id).orElse(null);
        if (type == null) return;

        List<SysDictType> children = this.findAllByField(SysDictType.Fields.pid, id);
        for (SysDictType child : children) {
            deleteCascade(child.getId());
        }

        if (type.getTypeCode() != null) {
            List<SysDictItem> items = itemRepository.findAll(Spec.<SysDictItem>of().eq(SysDictItem.Fields.typeCode, type.getTypeCode()));
            itemRepository.deleteAll(items);
        }

        repository.deleteById(id);
    }

    public boolean isTypeCodeExist(String typeCode, String excludeId) {
        return this.isFieldExist(excludeId, SysDictType.Fields.typeCode, typeCode);
    }

    @Transactional
    public SysDictType update(SysDictType input) {
        SysDictType db = repository.findById(input.getId()).orElse(null);
        if (db == null) {
            throw new IllegalArgumentException("字典类型不存在");
        }
        String oldTypeCode = db.getTypeCode();
        String newTypeCode = normalize(input.getTypeCode());
        if (!Objects.equals(oldTypeCode, newTypeCode)) {
            if (newTypeCode != null && isTypeCodeExist(newTypeCode, db.getId())) {
                throw new BusinessException("类型编码已存在");
            }
            if (oldTypeCode != null) {
                List<SysDictItem> items = itemRepository.findByTypeCode(oldTypeCode);
                if (newTypeCode == null && !items.isEmpty()) {
                    throw new BusinessException("存在字典项时不能清空类型编码");
                }
                if (newTypeCode != null) {
                    for (SysDictItem item : items) {
                        item.setTypeCode(newTypeCode);
                    }
                    itemRepository.saveAll(items);
                }
            }
        }
        db.setPid(input.getPid());
        db.setTypeCode(newTypeCode);
        db.setTypeLabel(input.getTypeLabel());
        db.setEnabled(input.getEnabled());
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
