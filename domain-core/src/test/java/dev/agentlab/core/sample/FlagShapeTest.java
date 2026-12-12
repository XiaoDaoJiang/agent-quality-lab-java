package dev.agentlab.core.sample;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class FlagShapeTest {
    @Test
    void rejectsAnExtraFlag() {
        assertThrows(IllegalArgumentException.class, () -> SelectionRules.choose(new int[] {1, 0, 0}));
    }
}
