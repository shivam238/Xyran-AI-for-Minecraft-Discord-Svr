package ai.xyran.common.shared;

import java.util.Arrays;

/**
 * Twelve 10-second buckets. Constant memory even on busy farms.
 */
public final class ActivityTracker {
    private final long[] epoch = new long[12];
    private final int[][] counts = new int[12][3];
    private final String[][] last = new String[12][2];

    public void record(long second, int type, String material) {
        long slot = second / 10L;
        int i = Math.floorMod(slot, 12);
        if (epoch[i] != slot) {
            epoch[i] = slot;
            Arrays.fill(counts[i], 0);
            Arrays.fill(last[i], null);
        }
        counts[i][type]++;
        if (type < 2) last[i][type] = material;
    }

    public String report(long second) {
        int[] total = new int[3];
        String[] recent = new String[2];
        for (long slot = second / 10L; slot > second / 10L - 12L; slot--) {
            int i = Math.floorMod(slot, 12);
            if (epoch[i] != slot) continue;
            for (int k = 0; k < 3; k++) total[k] += counts[i][k];
            for (int k = 0; k < 2; k++) if (recent[k] == null) recent[k] = last[i][k];
        }
        return "Last approx 2 min: " + total[0] + " broken" + label(recent[0]) + ", "
            + total[1] + " placed" + label(recent[1]) + ", " + total[2] + " hits dealt.";
    }

    private String label(String name) {
        return name == null ? "" : " (last: " + name + ")";
    }
}
