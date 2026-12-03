package io.github.jiangood.openadmin.modules.mail;

import lombok.Builder;
import lombok.Getter;
import lombok.Singular;

import java.util.List;

@Getter
@Builder
public class MailMessage {
    @Singular("to")
    private List<String> to;

    @Singular("cc")
    private List<String> cc;

    @Singular("bcc")
    private List<String> bcc;

    private String subject;

    private String html;

    @Singular("attachment")
    private List<MailAttachment> attachments;

    @Singular("inline")
    private List<MailInline> inlines;
}
