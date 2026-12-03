package io.github.jiangood.openadmin.modules.system.service;

import io.github.jiangood.openadmin.framework.data.BaseService;
import io.github.jiangood.openadmin.modules.system.entity.Article;
import io.github.jiangood.openadmin.modules.system.enums.ArticlePosition;
import io.github.jiangood.openadmin.modules.system.repository.ArticleRepository;
import io.github.jiangood.openadmin.util.BusinessException;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.Assert;

import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@RequiredArgsConstructor
@Service
public class ArticleService extends BaseService<Article> {
    private final ArticleRepository articleRepository;
    private final SysUserService sysUserService;
    private final SysFileService sysFileService;

    @Transactional
    public Article save(Article input, List<String> requestKeys) {
        if (input.isNew()) {
            if (articleRepository.existsByCode(input.getCode())) {
                throw new BusinessException("文章编码已存在");
            }
            Article result = articleRepository.save(input);
            // 与保存同事务确认临时文件：共享冲突时文章一并回滚，避免留下未确认的悬空引用
            sysFileService.confirmTempFiles(result);
            return result;
        }
        if (input.getCode() != null && !this.isUnique(input.getId(), Article.Fields.code, input.getCode())) {
            throw new BusinessException("文章编码已存在");
        }
        this.updateField(input, requestKeys);
        return articleRepository.findById(input.getId()).orElse(null);
    }

    @Transactional
    @Override
    public Article update(Article input, List<String> requestKeys) {
        Article old = articleRepository.findById(input.getId()).orElse(null);
        Assert.notNull(old, "文章不存在");

        if (input.getCode() != null && !this.isUnique(input.getId(), Article.Fields.code, input.getCode())) {
            throw new BusinessException("文章编码已存在");
        }

        // 先丢弃旧文件引用（与保存同事务，保存失败整体回滚）
        sysFileService.discardTempFiles(old);

        this.updateField(input, requestKeys);
        // 冲刷文章变更，避免随后带 clearAutomatically 的批量更新清空持久化上下文导致变更丢失
        articleRepository.flush();

        sysFileService.confirmTempFiles(input);

        return articleRepository.findById(input.getId()).orElse(null);
    }

    @Transactional
    @Override
    public void deleteById(String id) {
        Article article = articleRepository.findById(id).orElse(null);
        if (article == null) {
            return;
        }
        sysFileService.discardTempFiles(article);
        super.deleteById(id);
    }

    public Article getByCode(String code) {
        Article article = articleRepository.findByCode(code);
        if (article != null) {
            article.setCreateUserLabel(sysUserService.getNameById(article.getCreateUser()));
        }
        return article;
    }

    public List<Article> listByPosition(ArticlePosition position) {
        return articleRepository.findByPositionAndEnabledTrueOrderBySeqAsc(position);
    }

    public Map<String, List<Article>> listGroupedByPosition() {
        List<Article> articles = articleRepository.findByEnabledTrueOrderBySeqAsc();
        return articles.stream().collect(Collectors.groupingBy(
                a -> a.getPosition().name(),
                Collectors.toList()
        ));
    }
}
