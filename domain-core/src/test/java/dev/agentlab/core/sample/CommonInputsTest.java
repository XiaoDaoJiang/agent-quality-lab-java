package dev.agentlab.core.sample;

import java.util.Arrays;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class CommonInputsTest {
    @Test
    void matchesReorderedValues() {
        assertTrue(SelectionRules.matches(Arrays.asList("a", "b"), Arrays.asList("b", "a")));
    }

    @Test
    void selectsEitherSingleSide() {
        assertEquals(SelectionRules.Side.FIRST, SelectionRules.choose(new int[] {1, 0}));
        assertEquals(SelectionRules.Side.SECOND, SelectionRules.choose(new int[] {0, 1}));
    }

    @Test
    void comparesPresentValuesAndTwoAbsentValues() {
        assertTrue(SelectionRules.sameValue(null, null));
        assertTrue(SelectionRules.sameValue("a", "a"));
        assertFalse(SelectionRules.sameValue("a", "b"));
    }
}
