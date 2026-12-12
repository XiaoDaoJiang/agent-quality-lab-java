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
        if (empty(first) && empty(second)) {
            return true;
        } else if (empty(first) && !empty(second)) {
            return false;
        } else if (!empty(first) && empty(second)) {
            return false;
        } else if (first.size() != second.size()) {
            return false;
        }
        boolean found = false;
        for (T value : first) {
            for (T candidate : second) {
                found = value.equals(candidate);
                if (found) {
                    break;
                }
            }
            if (!found) {
                break;
            }
        }
        return found;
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
        if (flags[0] == 0 && flags[1] == 0) {
            throw new IllegalArgumentException("empty selection");
        } else if (flags[0] == 1 && flags[1] == 0) {
            return Side.FIRST;
        } else if (flags[0] == 0 && flags[1] == 1) {
            return Side.SECOND;
        } else if (flags[0] == 1 && flags[1] == 1) {
            return Side.BOTH;
        }
        throw new IllegalArgumentException("invalid selection");
    }
}
