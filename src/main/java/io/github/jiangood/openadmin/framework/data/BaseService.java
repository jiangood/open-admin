package io.github.jiangood.openadmin.framework.data;

import cn.hutool.core.bean.BeanUtil;
import io.github.jiangood.openadmin.framework.data.specification.Spec;
import jakarta.persistence.EntityManager;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Persistable;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.Assert;

import java.util.List;
import java.util.Optional;

public abstract class BaseService<T extends Persistable<String>> {
    @Autowired
    protected BaseRepository<T, String> repository;

    @Autowired
    private EntityManager entityManager;

    public List<T> findAll() {
        return repository.findAll();
    }

    public Page<T> findAll(Specification<T> spec, Pageable pageable) {
        return repository.findAll(spec, pageable);
    }

    public List<T> findAll(Sort sort) {
        return repository.findAll(sort);
    }

    public List<T> findAll(Specification<T> s, Sort sort) {
        return repository.findAll(s, sort);
    }

    public Optional<T> findById(String id) {
        return repository.findById(id);
    }

    public Spec<T> spec() {
        return Spec.of();
    }

    @Transactional
    public void deleteById(String id) {
        repository.deleteById(id);
    }

    @Transactional
    public T save(T t) {
        return repository.save(t);
    }

    @Transactional
    public T create(T entity) {
        Assert.state(entity.isNew(), "新增时不能携带id");
        return repository.save(entity);
    }

    @Transactional
    public T update(T input, List<String> fieldsToUpdate) {
        updateField(input, fieldsToUpdate);
        return repository.findById(((BaseEntity) input).getId()).orElse(null);
    }

    public T findByField(String key, Object value) {
        return repository.findOne(Spec.<T>of().eq(key, value)).orElse(null);
    }

    public List<T> findAllByField(String key, Object value) {
        return repository.findAll(Spec.<T>of().eq(key, value));
    }

    public boolean isFieldExist(String id, String fieldName, Object value) {
        Spec<T> spec = Spec.<T>of();
        if (id != null) {
            spec.ne("id", id);
        }
        spec.eq(fieldName, value);
        return repository.exists(spec);
    }

    public boolean isUnique(String id, String fieldName, Object value) {
        return !isFieldExist(id, fieldName, value);
    }

    @Transactional
    public void updateField(T entity, List<String> fieldsToUpdate) {
        Assert.notEmpty(fieldsToUpdate, "fieldsToUpdate不能为空");
        String id = (String) entityManager.getEntityManagerFactory()
                .getPersistenceUnitUtil().getIdentifier(entity);
        Assert.notNull(id, "id不能为空");

        T db = repository.findById(id).orElse(null);
        Assert.notNull(db, "数据不存在");

        for (String fieldName : fieldsToUpdate) {
            Object fieldValue = BeanUtil.getFieldValue(entity, fieldName);
            BeanUtil.setFieldValue(db, fieldName, fieldValue);
        }
    }
}
