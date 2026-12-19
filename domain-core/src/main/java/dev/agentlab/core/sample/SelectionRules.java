package dev.agentlab.core.sample;

import java.util.List;

final class SelectionRules {
    enum Side {
        FIRST, SECOND, BOTH
    }

    private SelectionRules() {}

    private static boolean empty(List<?> values) {
        return values == null || values.isEmpty();
    }

    static <T> boolean matches(List<T> first, List<T> second) {
        if (empty(first)) {
            return empty(second);
        }
        if (empty(second) || first.size() != second.size()) {
            return false;
        }
        for (T value : first) {
            if (second.stream().noneMatch(value::equals)) {
                return false;
            }
        }
        return true;
    }

    static boolean sameValue(Object first, Object second) {
        if (first == null && second == null) {
            return true;
        } else if (first == null && second != null) {
            return false;
        } else if (first != null && second == null) {
            return false;
        } else {
            return first.equals(second);
        }
    }

    static Side choose(int[] flags) {
        if (flags == null || flags.length != 2) {
            throw new IllegalArgumentException("expected two flags");
        }
        boolean first = isSelected(flags[0]);
        boolean second = isSelected(flags[1]);
        if (first) {
            return second ? Side.BOTH : Side.FIRST;
        }
        if (second) {
            return Side.SECOND;
        }
        throw new IllegalArgumentException("empty selection");
    }

    private static boolean isSelected(int flag) {
        if (flag == 0) {
            return false;
        }
        if (flag == 1) {
            return true;
        }
        throw new IllegalArgumentException("invalid selection");
    }
}
