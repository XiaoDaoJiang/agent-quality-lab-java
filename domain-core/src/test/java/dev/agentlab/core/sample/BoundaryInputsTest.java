package dev.agentlab.core.sample;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class BoundaryInputsTest {
    @Test
    void distinguishesEmptyAndUnequalCollections() {
        List<String> one = Collections.singletonList("a");
        assertTrue(SelectionRules.matches(null, Collections.emptyList()));
        assertFalse(SelectionRules.matches(null, one));
        assertFalse(SelectionRules.matches(one, null));
        assertFalse(SelectionRules.matches(one, Arrays.asList("a", "b")));
    }

    @Test
    void stopsAtFirstMissingValue() {
        assertFalse(SelectionRules.matches(Arrays.asList("a", "b"), Arrays.asList("a", "c")));
    }

    @Test
    void recordsDirectionalMatchingOfRepeatedValues() {
        List<String> repeated = Arrays.asList("a", "a");
        List<String> distinct = Arrays.asList("a", "b");
        assertTrue(SelectionRules.matches(repeated, distinct));
        assertFalse(SelectionRules.matches(distinct, repeated));
    }

    @Test
    void distinguishesOneAbsentValue() {
        assertFalse(SelectionRules.sameValue(null, "a"));
        assertFalse(SelectionRules.sameValue("a", null));
    }

    @Test
    void selectsBothAndRejectsUnusableFlags() {
        assertEquals(SelectionRules.Side.BOTH, SelectionRules.choose(new int[] {1, 1}));
        assertThrows(IllegalArgumentException.class, () -> SelectionRules.choose(new int[] {0, 0}));
        assertThrows(IllegalArgumentException.class, () -> SelectionRules.choose(new int[] {2, 1}));
        assertThrows(IllegalArgumentException.class, () -> SelectionRules.choose(new int[] {1, 2}));
    }
}
