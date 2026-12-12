package dev.agentlab.core.sample;

import java.util.Arrays;
import java.util.Collections;

import org.junit.jupiter.api.Test;

import dev.agentlab.core.sample.SequenceSummary.Phase;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SequenceSummaryTest {
    @Test
    void firstReadyTakesPrecedenceOverTheLastPhase() {
        assertEquals(Phase.READY, SequenceSummary.summarize(Arrays.asList(Phase.READY, Phase.DONE), true, true));
    }

    @Test
    void repeatingCompletionDependsOnTheStopFlag() {
        assertEquals(Phase.ACTIVE, SequenceSummary.summarize(Collections.singletonList(Phase.DONE), true, false));
        assertEquals(Phase.PAUSED, SequenceSummary.summarize(Collections.singletonList(Phase.DONE), true, true));
        assertEquals(Phase.DONE, SequenceSummary.summarize(Arrays.asList(Phase.DROPPED, Phase.DONE), false, false));
    }

    @Test
    void repeatingExpiredSequenceReturnsToReadyWhileRunning() {
        assertEquals(Phase.READY, SequenceSummary.summarize(Collections.singletonList(Phase.EXPIRED), true, false));
    }
}
