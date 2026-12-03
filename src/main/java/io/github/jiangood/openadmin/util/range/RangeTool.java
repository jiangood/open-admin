package io.github.jiangood.openadmin.util.range;

import cn.hutool.core.date.DateUtil;
import cn.hutool.core.text.CharSequenceUtil;
import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;

public class RangeTool {
    private RangeTool() {
    }

    public static final String SPLITTER = "/";

    public static Range<String> toStrRange(String str) {
        if (CharSequenceUtil.isBlank(str)) {
            return new Range<>();
        }

        int index = str.indexOf(SPLITTER);
        Range<String> range = new Range<>();

        if (index == -1) {
            String value = CharSequenceUtil.trim(str);
            range.setStart(CharSequenceUtil.emptyToNull(value));
        } else {
            String start = CharSequenceUtil.trim(str.substring(0, index));
            String end = CharSequenceUtil.trim(str.substring(index + 1));

            range.setStart(CharSequenceUtil.emptyToNull(start));
            range.setEnd(CharSequenceUtil.emptyToNull(end));
        }

        return range;
    }

    public static Range<BigDecimal> toBigDecimalRange(String str) {
        Range<String> range = toStrRange(str);
        Range<BigDecimal> r = new Range<>();

        r.setStart(range.getStart() == null ? null : new BigDecimal(range.getStart()));
        r.setEnd(range.getEnd() == null ? null : new BigDecimal(range.getEnd()));
        return r;
    }

    public static Range<Long> toLongRange(String str) {
        Range<String> range = toStrRange(str);
        Range<Long> r = new Range<>();

        r.setStart(range.getStart() == null ? null : Long.parseLong(range.getStart()));
        r.setEnd(range.getEnd() == null ? null : Long.parseLong(range.getEnd()));
        return r;
    }

    public static Range<Integer> toIntRange(String str) {
        Range<String> range = toStrRange(str);
        Range<Integer> r = new Range<>();

        r.setStart(range.getStart() == null ? null : Integer.parseInt(range.getStart()));
        r.setEnd(range.getEnd() == null ? null : Integer.parseInt(range.getEnd()));
        return r;
    }

    public static Range<LocalDateTime> toDateRange(String str) {
        Range<String> range = toStrRange(str);
        Range<LocalDateTime> r = new Range<>();
        r.setStart(range.getStart() == null ? null : LocalDateTime.from(DateUtil.parse(range.getStart()).toInstant().atZone(ZoneId.systemDefault())));
        r.setEnd(range.getEnd() == null ? null : LocalDateTime.from(DateUtil.parse(range.getEnd()).toInstant().atZone(ZoneId.systemDefault())));

        if (r.getEnd() != null) {
            r.setEnd(LocalDateTime.from(r.getEnd().toLocalDate().atTime(LocalTime.MAX)));
        }

        return r;
    }
}
