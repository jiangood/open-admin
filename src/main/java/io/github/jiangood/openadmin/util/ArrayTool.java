package io.github.jiangood.openadmin.util;

import cn.hutool.core.lang.Pair;
import io.github.jiangood.openadmin.util.range.IntRange;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Objects;
import java.util.function.Predicate;

public class ArrayTool {
    private ArrayTool() {
    }

    public static boolean containsType(Object[] arr, Class<?> clazz) {
        if (arr == null) {
            return false;
        }
        for (Object o : arr) {
            if (o != null && o.getClass() == clazz) {
                return true;
            }
        }
        return false;
    }

    public static boolean isAllType(Object[] arr, Class<?> clazz) {
        if (arr == null || arr.length == 0) {
            return false;
        }
        for (Object o : arr) {
            if (o == null || o.getClass() != clazz) {
                return false;
            }
        }
        return true;
    }

    public static List<Pair<Object, IntRange>> findContinuousSame(Object[] arr) {
        List<Pair<Object, IntRange>> list = new ArrayList<>();
        if (arr == null || arr.length == 0) {
            return list;
        }

        int i = 0;
        while (i < arr.length) {
            Object currentElement = arr[i];
            int start = i;

            while (i < arr.length && Objects.equals(arr[i], currentElement)) {
                i++;
            }

            int end = i - 1;
            if (start != end) {
                list.add(new Pair<>(currentElement, new IntRange(start, end)));
            }
        }

        return list;
    }

    public static String[] toStrArr(List<String> list) {
        if (list == null) {
            return new String[0];
        }
        String[] arr = new String[list.size()];
        for (int i = 0; i < list.size(); i++) {
            String s = list.get(i);
            arr[i] = s;
        }
        return arr;
    }

    public static <T> int findIndex(T[] arr, Predicate<T> fn) {
        for (int i = 0; i < arr.length; i++) {
            T t = arr[i];
            if (fn.test(t)) {
                return i;
            }
        }

        return -1;
    }

    public static <T> List<T> toList(T[] arr) {
        if (arr == null || arr.length == 0) {
            return new ArrayList<>();
        }
        return Arrays.asList(arr);
    }
}
