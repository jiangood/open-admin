package io.github.jiangood.openadmin.util;

import java.math.BigDecimal;
import java.math.RoundingMode;

public class AmtTool {
    private AmtTool() {
    }

    public static int yuanToFen(BigDecimal yuan) {
        BigDecimal dFen = yuan.multiply(new BigDecimal("100"))
                .setScale(0, RoundingMode.HALF_UP);
        return dFen.intValueExact();
    }

    public static BigDecimal fenToYuan(int fen) {
        BigDecimal dFen = new BigDecimal(fen);

        return dFen.divide(new BigDecimal("100"))
                .setScale(2, RoundingMode.HALF_UP);
    }

    public static BigDecimal round(BigDecimal amt) {
        return amt.setScale(2, RoundingMode.HALF_UP);
    }

    public static String toPlainString(BigDecimal n) {
        if (n == null) {
            return "";
        }
        return n.stripTrailingZeros().toPlainString();
    }
}
