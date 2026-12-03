package io.github.jiangood.openadmin.util;

import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import static org.junit.jupiter.api.Assertions.*;

class AmtToolTest {
    @Test
    void testYuanToFen() {
        BigDecimal yuan = new BigDecimal("123.45");
        int fen = AmtTool.yuanToFen(yuan);
        assertEquals(12345, fen);

        yuan = new BigDecimal("123");
        fen = AmtTool.yuanToFen(yuan);
        assertEquals(12300, fen);

        yuan = new BigDecimal("-123.45");
        fen = AmtTool.yuanToFen(yuan);
        assertEquals(-12345, fen);

        yuan = new BigDecimal("123.456");
        fen = AmtTool.yuanToFen(yuan);
        assertEquals(12346, fen);
    }

    @Test
    void testFenToYuan() {
        int fen = 12345;
        BigDecimal yuan = AmtTool.fenToYuan(fen);
        assertNotNull(yuan);
        assertEquals(new BigDecimal("123.45"), yuan);

        fen = 12300;
        yuan = AmtTool.fenToYuan(fen);
        assertNotNull(yuan);
        assertEquals(new BigDecimal("123.00"), yuan);

        fen = -12345;
        yuan = AmtTool.fenToYuan(fen);
        assertNotNull(yuan);
        assertEquals(new BigDecimal("-123.45"), yuan);

        fen = 0;
        yuan = AmtTool.fenToYuan(fen);
        assertNotNull(yuan);
        assertEquals(new BigDecimal("0.00"), yuan);
    }

    @Test
    void testRound() {
        BigDecimal amt = new BigDecimal("123.456");
        BigDecimal rounded = AmtTool.round(amt);
        assertNotNull(rounded);
        assertEquals(new BigDecimal("123.46"), rounded);

        amt = new BigDecimal("123");
        rounded = AmtTool.round(amt);
        assertNotNull(rounded);
        assertEquals(new BigDecimal("123.00"), rounded);

        amt = new BigDecimal("-123.456");
        rounded = AmtTool.round(amt);
        assertNotNull(rounded);
        assertEquals(new BigDecimal("-123.46"), rounded);
    }

    @Test
    void testToPlainString() {
        BigDecimal n = new BigDecimal("123.45");
        String result = AmtTool.toPlainString(n);
        assertNotNull(result);
        assertEquals("123.45", result);

        n = new BigDecimal("123");
        result = AmtTool.toPlainString(n);
        assertNotNull(result);
        assertEquals("123", result);

        n = new BigDecimal("123.4500");
        result = AmtTool.toPlainString(n);
        assertNotNull(result);
        assertEquals("123.45", result);

        result = AmtTool.toPlainString(null);
        assertNotNull(result);
        assertEquals("", result);
    }
}
