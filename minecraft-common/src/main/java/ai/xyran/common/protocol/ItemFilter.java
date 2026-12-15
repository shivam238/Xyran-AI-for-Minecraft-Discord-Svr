package ai.xyran.common.protocol;

import java.util.List;

/**
 * Shared item filter alias resolver across all Paper server versions.
 */
public final class ItemFilter {
    private ItemFilter() {}

    public static List<String> resolveFilter(String filter) {
        if (filter == null) return List.of();
        switch (filter) {
            case "iron":
            case "gold":
            case "netherite":
                return List.of(filter + "_ingot");
            case "totem":
                return List.of("totem_of_undying");
            case "rocket":
                return List.of("firework_rocket");
            case "chicken":
                return List.of("chicken", "cooked_chicken");
            case "beef":
            case "steak":
                return List.of("beef", "cooked_beef");
            case "pork":
            case "porkchop":
                return List.of("porkchop", "cooked_porkchop");
            case "mutton":
                return List.of("mutton", "cooked_mutton");
            case "rabbit":
                return List.of("rabbit", "cooked_rabbit");
            case "cod":
                return List.of("cod", "cooked_cod");
            case "salmon":
                return List.of("salmon", "cooked_salmon");
            case "fish":
                return List.of("cod", "cooked_cod", "salmon", "cooked_salmon");
            case "potato":
                return List.of("potato", "baked_potato");
            default:
                return List.of(filter);
        }
    }
}
