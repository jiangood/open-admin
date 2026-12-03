package io.github.jiangood.openadmin.util;

import cn.hutool.core.collection.CollUtil;
import tools.jackson.core.JacksonException;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.*;
import tools.jackson.databind.json.JsonMapper;
import lombok.extern.slf4j.Slf4j;

import java.io.IOException;
import io.github.jiangood.openadmin.util.datetime.SafeDateFormat;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Slf4j
public class JsonTool {
    private JsonTool() {
    }

    private static final ObjectMapper om = JsonMapper.builder()
            .configure(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, false)
            .configure(SerializationFeature.FAIL_ON_EMPTY_BEANS, false)
            .defaultDateFormat(new SafeDateFormat())
            .build();

    public static <T> T convert(Object fromValue, Class<T> toValueType) {
        ObjectMapper om = new ObjectMapper();
        return om.convertValue(fromValue, toValueType);
    }

    @SuppressWarnings("unchecked")
    public static <T> T clone(T bean) {
        String json = toJsonQuietly(bean);
        Class<T> cls = (Class<T>) bean.getClass();
        return jsonToBeanQuietly(json, cls);
    }

    @SuppressWarnings("unchecked")
    public static <T> List<T> clone(List<T> list) {
        if (CollUtil.isEmpty(list)) {
            return new ArrayList<>();
        }
        String json = toJsonQuietly(list);
        Class<T> cls = (Class<T>) list.get(0).getClass();
        return jsonToBeanListQuietly(json, cls);
    }

    public static String toJson(Object o) throws JacksonException {
        if (o == null) {
            return null;
        }
        return om.writeValueAsString(o);
    }

    public static String toJsonQuietly(Object o) {
        if (o == null) {
            return null;
        }
        try {
            return toJson(o);
        } catch (JacksonException e) {
            log.error("JSON序列化失败", e);
        }
        return null;
    }

    public static String toPrettyJsonQuietly(Object o) {
        if (o == null) {
            return null;
        }
        try {
            return om.writerWithDefaultPrettyPrinter().writeValueAsString(o);
        } catch (JacksonException e) {
            log.error("JSON格式化输出失败", e);
        }
        return null;
    }

    public static <T> T jsonToBean(String json, Class<T> cls) {
        if (json == null) {
            return null;
        }

        return om.readValue(json, cls);
    }

    public static <T> T jsonToBean(byte[] json, Class<T> cls) {
        if (json == null) {
            return null;
        }

        return om.readValue(json, cls);
    }

    public static <T> T jsonToBean(String json, TypeReference<T> valueTypeRef) {
        if (json == null) {
            return null;
        }

        return om.readValue(json, valueTypeRef);
    }

    public static <T> T jsonToBeanQuietly(String json, Class<T> cls) {
        if (json == null) {
            return null;
        }
        try {
            return jsonToBean(json, cls);
        } catch (Exception e) {
            log.error("JSON转实体失败", e);
        }
        return null;
    }

    public static <T> List<T> jsonToBeanListQuietly(String json, Class<T> cls) {
        if (json == null) {
            return List.of();
        }
        try {
            ObjectMapper mapper = om;
            JavaType javaType = mapper.getTypeFactory().constructParametricType(ArrayList.class, cls);
            return mapper.readValue(json, javaType);
        } catch (Exception e) {
            log.error("JSON转实体列表失败", e);
        }
        return List.of();
    }

    @SuppressWarnings("unchecked")
    public static <T> List<T> jsonToListQuietly(String json) {
        if (json == null) {
            return List.of();
        }
        try {
            ObjectMapper mapper = om;
            return mapper.readValue(json, List.class);
        } catch (Exception e) {
            log.error("JSON转列表失败", e);
        }
        return List.of();
    }

    public static Object jsonToBeanQuietly(String json) {
        if (json == null) {
            return null;
        }
        return jsonToBeanQuietly(json, Object.class);
    }

    public static Map<String, Object> jsonToMapQuietly(String json) {
        if (json != null && !json.isEmpty()) {
            try {
                return om.readValue(json, new TypeReference<HashMap<String, Object>>() {
                });
            } catch (Exception e) {
                log.error("JSON转Map失败", e);
            }
        }

        return new HashMap<>();
    }

    public static Map<String, Object> jsonToMap(String json) {
        if (json != null && !json.isEmpty()) {
            return om.readValue(json, new TypeReference<HashMap<String, Object>>() {
            });
        }
        return new HashMap<>();
    }

    public static Map<String, String> jsonToMapStringStringQuietly(String json) {
        if (json == null) {
            return Map.of();
        }
        try {
            return om.readValue(json, new TypeReference<HashMap<String, String>>() {
            });
        } catch (JacksonException e) {
            log.error("JSON转Map<String,String>失败", e);
        }
        return Map.of();
    }

    public static JsonNode readTree(String json) throws JacksonException {
        return om.reader().readTree(json);
    }

    public static ObjectMapper getObjectMapper() {
        return om;
    }
}
