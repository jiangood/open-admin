package io.github.jiangood.openadmin.modules.job;

import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import org.quartz.Job;

import java.util.Map;

@Getter
@Setter
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class JobDefinition {
    private String key;

    @JsonIgnore
    private Class<? extends Job> jobClass;

    private String name;

    private String cron;

    private Boolean enabled;

    private Map<String, Object> jobData;

    private String extraInfo;

    @JsonIgnore
    @Builder.Default
    private boolean autoRegister = true;

    public String getJobClassName() {
        return jobClass == null ? null : jobClass.getName();
    }
}
