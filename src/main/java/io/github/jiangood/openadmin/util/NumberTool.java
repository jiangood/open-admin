package io.github.jiangood.openadmin.util;

import cn.hutool.core.util.NumberUtil;

import java.math.BigDecimal;
import java.math.RoundingMode;

public class NumberTool {
    private NumberTool() {
    }

    public static String formatNumber(double number, int decimalPlaces) {
        if (decimalPlaces < 0) {
            throw new IllegalArgumentException("小数位数不能为负数: " + decimalPlaces);
        }

        BigDecimal bd = BigDecimal.valueOf(number);
        bd = bd.setScale(decimalPlaces, RoundingMode.HALF_UP);

        return bd.stripTrailingZeros().toPlainString();
    }

    public static Number tryGetNumber(String str) {
        if (!NumberUtil.isNumber(str)) {
            return null;
        }

        if (str.contains(".")) {
            return Float.parseFloat(str);
        }

        return Integer.parseInt(str);
    }
}
