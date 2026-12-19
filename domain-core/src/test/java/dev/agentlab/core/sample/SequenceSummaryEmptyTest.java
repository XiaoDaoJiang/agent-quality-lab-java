package dev.agentlab.core.sample;

import java.util.Collections;

import org.junit.jupiter.api.Test;

import dev.agentlab.core.sample.SequenceSummary.Phase;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SequenceSummaryEmptyTest {
    @Test
    void emptySequenceIsReady() {
        assertEquals(Phase.READY, SequenceSummary.summarize(Collections.emptyList(), false, false));
    }
}
