package dev.agentlab.core.sample;

import java.util.Arrays;
import java.util.List;

final class SequenceSummary {
    enum Phase {
        READY, ACTIVE, DONE, DROPPED, EXPIRED, PAUSED
    }

    private SequenceSummary() {}

    static Phase summarize(List<Phase> phases, boolean repeating, boolean stopped) {
        if (phases.isEmpty() || phases.get(0).equals(Phase.READY)) {
            return Phase.READY;
        }

        if (phases.get(phases.size() - 1).equals(Phase.DONE)
            && Arrays.asList(Phase.DONE, Phase.DROPPED).containsAll(phases.subList(0, phases.size() - 1))) {
            if (repeating && stopped) {
                return Phase.PAUSED;
            }
            return repeating ? Phase.ACTIVE : Phase.DONE;
        }

        if (phases.stream().allMatch(value -> value.equals(Phase.DROPPED))) {
            return (repeating && !stopped) ? Phase.ACTIVE : Phase.DROPPED;
        }

        if (phases.stream().allMatch(value -> value.equals(Phase.EXPIRED))) {
            return (repeating && !stopped) ? Phase.READY : Phase.EXPIRED;
        }

        if (phases.get(phases.size() - 1).equals(Phase.PAUSED)) {
            return (repeating && !stopped) ? Phase.ACTIVE : Phase.PAUSED;
        }

        if (phases.get(phases.size() - 1).equals(Phase.DROPPED)
            && phases.subList(0, phases.size() - 1).stream().anyMatch(value -> !value.equals(Phase.DROPPED))) {
            return (repeating && !stopped) ? Phase.ACTIVE : Phase.PAUSED;
        }

        List<Phase> activeCandidates = Arrays.asList(Phase.ACTIVE, Phase.EXPIRED, Phase.DROPPED, Phase.DONE);
        if (phases.stream().allMatch(value -> value.equals(Phase.ACTIVE))
            || (phases.stream().anyMatch(activeCandidates::contains) && phases.stream().distinct().count() > 1)) {
            return Phase.ACTIVE;
        }

        return Phase.ACTIVE;
    }
}
