package ai.xyran.common.shared;

import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.StringJoiner;

/**
 * Small 11x11x11 local block sampler, spread over ticks by the caller.
 */
public final class BuildSurvey {
    public static final int SIDE = 11;
    public static final int VOLUME = SIDE * SIDE * SIDE;

    public final Map<String, Integer> blocks = new HashMap<>();
    public final int[] heights = new int[SIDE * SIDE];
    public int cursor;
    public int solid;
    public int skipped;
    public int minX = SIDE, minY = SIDE, minZ = SIDE;
    public int maxX = -SIDE, maxY = -SIDE, maxZ = -SIDE;

    public int dx() { return cursor % SIDE - SIDE / 2; }
    public int dy() { return cursor / (SIDE * SIDE) - SIDE / 2; }
    public int dz() { return (cursor / SIDE) % SIDE - SIDE / 2; }

    public void add(String block) {
        if (block == null) {
            skipped++;
        } else if (!block.isEmpty()) {
            // Omit valuable deposits and containers from material summaries.
            if (block.endsWith("_ore") || block.contains("chest") || block.contains("shulker")
                || block.equals("ancient_debris") || block.equals("barrel")) {
                block = "other";
            }
            blocks.merge(block, 1, Integer::sum);
            minX = Math.min(minX, dx());
            minY = Math.min(minY, dy());
            minZ = Math.min(minZ, dz());
            maxX = Math.max(maxX, dx());
            maxY = Math.max(maxY, dy());
            maxZ = Math.max(maxZ, dz());
            solid++;
            heights[cursor % (SIDE * SIDE)] = dy() + SIDE / 2 + 1;
        }
        cursor++;
    }

    public String report() {
        StringJoiner top = new StringJoiner(", ");
        blocks.entrySet().stream()
            .sorted(Map.Entry.<String, Integer>comparingByValue().reversed())
            .limit(4)
            .forEach(e -> top.add(e.getKey() + " x" + e.getValue()));
        String span = solid == 0 ? "none" : (maxX - minX + 1) + "x" + (maxY - minY + 1) + "x" + (maxZ - minZ + 1);
        long columns = Arrays.stream(heights).filter(h -> h > 0).count();
        return "11x11x11 sample: " + solid + " non-air blocks, span XYZ " + span
            + ", " + columns + "/121 columns occupied. Top: " + (solid == 0 ? "none" : top)
            + ". Unsampled: " + skipped + ".";
    }
}
