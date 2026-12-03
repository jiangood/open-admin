package io.github.jiangood.openadmin.modules.mail;

import cn.hutool.core.util.StrUtil;
import cn.hutool.extra.mail.MailAccount;
import io.github.jiangood.openadmin.framework.proxy.ProxySettings;
import io.github.jiangood.openadmin.util.BusinessException;

public final class MailProxyProperties {
    private MailProxyProperties() {
    }

    public static void apply(MailAccount account, ProxySettings proxy) {
        if (proxy == null || !proxy.configured()) {
            return;
        }

        if (proxy.type() == ProxySettings.Type.SOCKS5) {
            if (StrUtil.isNotBlank(proxy.username())) {
                throw new BusinessException("SOCKS5 代理不支持账号密码，需要认证请改用 http://用户名:密码@主机:端口");
            }
            account.setCustomProperty("mail.smtp.socks.host", proxy.host())
                    .setCustomProperty("mail.smtp.socks.port", String.valueOf(proxy.port()));
            return;
        }

        account.setCustomProperty("mail.smtp.proxy.host", proxy.host())
                .setCustomProperty("mail.smtp.proxy.port", String.valueOf(proxy.port()));
        if (StrUtil.isNotBlank(proxy.username())) {
            account.setCustomProperty("mail.smtp.proxy.user", proxy.username())
                    .setCustomProperty("mail.smtp.proxy.password", StrUtil.nullToEmpty(proxy.password()));
        }
    }
}
