package io.github.jiangood.openadmin.util.datetime;

import cn.hutool.core.text.CharSequenceUtil;
import io.github.jiangood.openadmin.util.range.Range;
import org.springframework.util.Assert;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.YearMonth;
import java.time.format.DateTimeFormatter;
import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.List;

public class DateTool {
    public static final int ISO_DATE_LEN = 21;

    private DateTool() {
    }

    public static boolean isIsoDateRange(String s) {
        if (s == null) {
            return false;
        }
        return s.length() == ISO_DATE_LEN && !s.contains("/") && CharSequenceUtil.count(s, "-") == 4;
    }

    public static boolean isBetween(String date, String begin, String end) {
        Assert.state(date != null, "时间不能为空");
        Assert.state(begin != null, "开始时间不能为空");
        Assert.state(end != null, "结束时间不能为空");
        int b = begin.length();
        int e = end.length();
        int d = date.length();
        Assert.state(b == e && d == b, "时间长度不一致");

        return date.compareTo(begin) >= 0 && date.compareTo(end) <= 0;
    }

    public static List<String> allDaysOfMonth(LocalDate month) {
        String str = month.format(DateTimeFormatter.ofPattern("yyyy-MM-"));

        int d1 = 1;
        int d2 = month.lengthOfMonth();

        ArrayList<String> list = new ArrayList<>(31);
        for (int i = d1; i <= d2; i++) {
            String day = i < 10 ? ("0" + i) : String.valueOf(i);
            list.add(str + day);
        }

        return list;
    }

    public static long count(Range<String> between) {
        return count(between.getStart(), between.getEnd());
    }

    public static long count(String begin, String end) {
        Assert.hasText(begin, "开始时间不能为空");
        Assert.hasText(end, "结束时间不能为空");
        Assert.state(begin.length() == end.length(), "时间段的长度不一致");
        Assert.state(begin.compareTo(end) <= 0, "开始时间不能大于结束时间");
        if (begin.equals(end)) {
            return 1;
        }

        if (begin.length() == 4) {
            return (long) Integer.parseInt(end) - Integer.parseInt(begin) + 1;
        }
        if (begin.length() == 10) {
            LocalDate a = LocalDate.parse(begin);
            LocalDate b = LocalDate.parse(end);
            return ChronoUnit.DAYS.between(a, b) + 1;
        }

        if (begin.length() == 7) {
            if (begin.contains("Q")) {
                String by = begin.substring(0, 4);
                String ey = end.substring(0, 4);

                String bq = begin.substring(6);
                String eq = end.substring(6);

                int year = Integer.parseInt(ey) - Integer.parseInt(by);
                int quarter = Integer.parseInt(eq) - Integer.parseInt(bq);

                return year * 4L + quarter + 1;
            } else {
                YearMonth a = YearMonth.parse(begin);
                YearMonth b = YearMonth.parse(end);
                return ChronoUnit.MONTHS.between(a, b) + 1;
            }
        }

        throw new IllegalArgumentException();
    }

    public static int days(LocalDateTime a, LocalDateTime b) {
        return (int) ChronoUnit.DAYS.between(a.toLocalDate(), b.toLocalDate());
    }

    public static long days(LocalDate a, LocalDate b) {
        return ChronoUnit.DAYS.between(a, b);
    }

    public static int getYearByYearMonthStr(String yyyyMM) {
        String year = yyyyMM.substring(0, 4);
        return Integer.parseInt(year);
    }

    public static int getYear(LocalDate date) {
        return date.getYear();
    }

    public static int getMonth(LocalDate date) {
        return date.getMonthValue();
    }

    public static String getLastMonthOfTheSameYear(String yyyyMM) {
        YearMonth month = YearMonth.parse(yyyyMM);
        YearMonth lastMonth = month.minusMonths(1);

        if (month.getYear() != lastMonth.getYear()) {
            return null;
        }

        return lastMonth.format(DateTimeFormatter.ofPattern("yyyy-MM"));
    }
}
