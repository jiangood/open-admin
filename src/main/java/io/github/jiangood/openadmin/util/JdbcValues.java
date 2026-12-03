package io.github.jiangood.openadmin.util;

import java.sql.Timestamp;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.Date;

public class JdbcValues {
    private JdbcValues() {
    }

    public static String str(Object o) {
        return o == null ? "" : String.valueOf(o);
    }

    public static String strTrim(Object o) {
        return o == null ? "" : String.valueOf(o).trim();
    }

    public static String strOrNull(Object o) {
        return o == null ? null : String.valueOf(o);
    }

    public static long asLong(Object o) {
        if (o instanceof Number n) {
            return n.longValue();
        }
        if (o == null) {
            return 0L;
        }
        String s = String.valueOf(o).trim();
        try {
            return Long.parseLong(s);
        } catch (NumberFormatException ignored) {
        }
        try {
            return (long) Double.parseDouble(s);
        } catch (NumberFormatException e) {
            return 0L;
        }
    }

    public static long roundedLong(Object o) {
        if (o instanceof Number n) {
            return n.longValue();
        }
        if (o == null) {
            return 0L;
        }
        try {
            return Math.round(Double.parseDouble(String.valueOf(o)));
        } catch (NumberFormatException e) {
            return 0L;
        }
    }

    public static int asInt(Object o, int def) {
        if (o instanceof Number n) {
            return n.intValue();
        }
        if (o == null) {
            return def;
        }
        try {
            return Integer.parseInt(String.valueOf(o).trim());
        } catch (NumberFormatException e) {
            return def;
        }
    }

    public static double asDouble(Object o, double def) {
        if (o instanceof Number n) {
            return n.doubleValue();
        }
        if (o == null) {
            return def;
        }
        try {
            return Double.parseDouble(String.valueOf(o));
        } catch (NumberFormatException e) {
            return def;
        }
    }

    public static double asDoubleNaN(Object o) {
        return asDouble(o, Double.NaN);
    }

    public static boolean bool(Object o) {
        Boolean value = triBool(o);
        return value != null && value;
    }

    public static Boolean triBool(Object o) {
        if (o == null) {
            return null;
        }
        if (o instanceof Boolean b) {
            return b;
        }
        if (o instanceof Number n) {
            return n.intValue() != 0;
        }
        String s = str(o).trim().toLowerCase();
        if (s.isEmpty()) {
            return null;
        }
        if ("1".equals(s) || "true".equals(s)) {
            return true;
        }
        if ("0".equals(s) || "false".equals(s)) {
            return false;
        }
        return null;
    }

    public static LocalDateTime localDateTime(Object o) {
        if (o == null) {
            return null;
        }
        if (o instanceof LocalDateTime ldt) {
            return ldt;
        }
        if (o instanceof Timestamp ts) {
            return ts.toLocalDateTime();
        }
        if (o instanceof Date date) {
            return new Timestamp(date.getTime()).toLocalDateTime();
        }
        return null;
    }

    public static Long epochSec(Object o) {
        if (o == null) {
            return null;
        }
        try {
            if (o instanceof Instant instant) {
                return instant.getEpochSecond();
            }
            if (o instanceof Timestamp ts) {
                return ts.toInstant().getEpochSecond();
            }
            if (o instanceof LocalDateTime ldt) {
                return ldt.atZone(ZoneId.systemDefault()).toEpochSecond();
            }
            if (o instanceof Date d) {
                return d.getTime() / 1000;
            }
            if (o instanceof Number n) {
                return n.longValue();
            }
            String s = str(o).trim();
            return s.isEmpty() ? null : LocalDateTime.parse(s.replace(' ', 'T'))
                    .atZone(ZoneId.systemDefault()).toEpochSecond();
        } catch (Exception e) {
            return null;
        }
    }

    public static Long longOrNull(Object o) {
        if (o instanceof Number n) {
            return n.longValue();
        }
        if (o == null) {
            return null;
        }
        try {
            return Long.parseLong(String.valueOf(o).trim());
        } catch (NumberFormatException e) {
            return null;
        }
    }

    public static Integer intOrNull(Object o) {
        if (o instanceof Number n) {
            return n.intValue();
        }
        if (o == null) {
            return null;
        }
        try {
            return Integer.parseInt(String.valueOf(o).trim());
        } catch (NumberFormatException e) {
            return null;
        }
    }
}
