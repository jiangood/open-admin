package io.github.jiangood.openadmin.util;

import cn.hutool.core.date.DateUtil;
import cn.hutool.core.io.unit.DataSizeUtil;

import java.time.LocalDateTime;
import java.time.ZoneId;

public class FriendlyTool {
    private FriendlyTool() {
    }

    private static final long MINUTE_1 = 60L * 1000;
    private static final long HOUR_1 = 60L * 60 * 1000;
    private static final long DAY_1 = 24 * HOUR_1;
    private static final long MONTH_1 = 30 * DAY_1;
    private static final long YEAR_1 = 365 * DAY_1;

    public static String getPercentage(double value, int decimalPlaces) {
        return String.format("%1$." + decimalPlaces + "f%%", value * 100);
    }

    public static String getBoolean(boolean value) {
        return value ? "是" : "否";
    }

    public static String getIconBoolean(boolean value) {
        return value ? "✓" : "✗";
    }

    public static String getDataSize(long size) {
        return DataSizeUtil.format(size);
    }

    public static String getPastTime(LocalDateTime date) {
        if (date == null) {
            throw new IllegalArgumentException("日期参数不能为空");
        }

        long between = System.currentTimeMillis() - date.atZone(ZoneId.systemDefault()).toInstant().toEpochMilli();
        if (between < MINUTE_1) {
            return "刚刚";
        }
        if (between < HOUR_1) {
            return (between / MINUTE_1) + "分钟前";
        }

        if (between < DAY_1) {
            return (between / HOUR_1) + "小时前";
        }

        if (between < MONTH_1) {
            return (between / DAY_1) + "天前";
        }
        if (between < YEAR_1) {
            return (between / MONTH_1) + "个月前";
        }
        return (between / YEAR_1) + "年前";
    }

    public static String getTimeDiff(LocalDateTime startTime, LocalDateTime endTime) {
        return getTimeDiff(
                startTime.atZone(ZoneId.systemDefault()).toInstant().toEpochMilli(),
                endTime.atZone(ZoneId.systemDefault()).toInstant().toEpochMilli());
    }

    public static String getTimeDiff(long startTime, long endTime) {
        if (startTime > endTime) {
            return "时间错误";
        }

        long between = endTime - startTime;

        return DateUtil.formatBetween(between, cn.hutool.core.date.BetweenFormatter.Level.SECOND);
    }
}
