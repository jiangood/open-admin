package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.framework.data.BaseService;
import io.github.jiangood.openadmin.modules.system.entity.SysDictItem;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SysDictItemService extends BaseService<SysDictItem> {
    @Transactional
    public SysDictItem save(SysDictItem input) {
        if (input.isNew()) {
            return repository.save(input);
        }

        SysDictItem db = repository.findById(input.getId()).orElse(null);
        if (db == null) {
            throw new IllegalArgumentException("字典项不存在");
        }
        db.setTypeCode(input.getTypeCode());
        db.setCode(input.getCode());
        db.setLabel(input.getLabel());
        db.setEnabled(input.getEnabled());
        db.setColor(input.getColor());
        db.setSeq(input.getSeq());
        return db;
    }
}
