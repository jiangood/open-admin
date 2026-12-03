package io.github.jiangood.openadmin.util;

import cn.hutool.extra.spring.SpringUtil;
import io.github.jiangood.openadmin.framework.data.JdbcRunner;
import org.apache.commons.lang3.StringUtils;

import java.io.Serializable;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.locks.ReentrantLock;

public class IdTool implements Serializable {
    private IdTool() {
    }

    private static final ReentrantLock LOCK = new ReentrantLock();
    private static long lastTimestamp = 0;
    private static long lastRandB = 0;

    public static synchronized String nextIdByDb(String tableName, String prefix, int numLen) {
        int seq = getIdByDb(tableName, prefix) + 1;
        String id = StringUtils.leftPad(String.valueOf(seq), numLen, '0');
        return prefix + id;
    }

    private static synchronized int getIdByDb(String tableName, String prefix) {
        int codeIndex = prefix.length() + 2;
        String sql = "select max(CAST(SUBSTR(id,?) as signed)) as seq  from " + tableName + " where id like ?";
        Map<String, Object> map = SpringUtil.getBean(JdbcRunner.class).findOne(sql, codeIndex, prefix + "%");
        Object seq = map.get("seq");
        if (seq == null) {
            return 0;
        }
        return Integer.parseInt(seq.toString());
    }

    public static String uuidV7() {
        LOCK.lock();
        try {
            long timestamp = System.currentTimeMillis();

            if (timestamp == lastTimestamp) {
                lastRandB++;
            } else {
                lastTimestamp = timestamp;
                lastRandB = ThreadLocalRandom.current().nextLong();
            }

            long msb = (timestamp << 16)
                    | (ThreadLocalRandom.current().nextLong() & 0x0fffL);
            msb = (msb & 0xffffffffffff0fffL) | 0x0000000000007000L;

            long lsb = (lastRandB & 0x3fffffffffffffffL) | 0x8000000000000000L;

            return new UUID(msb, lsb).toString().replace("-", "");
        } finally {
            LOCK.unlock();
        }
    }
}
