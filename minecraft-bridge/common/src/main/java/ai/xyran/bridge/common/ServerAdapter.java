package ai.xyran.bridge.common;

import ai.xyran.common.protocol.LinkJob;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;

/**
 * Version-independent Paper/Bukkit adapter contract for XyranBridge.
 */
public interface ServerAdapter {
    final class PlayerSummary {
        public final UUID uuid;
        public final String name;
        public final boolean visible;
        public final boolean op;
        public final boolean hasUsePermission;

        public PlayerSummary(UUID uuid, String name, boolean visible, boolean op, boolean hasUsePermission) {
            this.uuid = uuid;
            this.name = name;
            this.visible = visible;
            this.op = op;
            this.hasUsePermission = hasUsePermission;
        }
    }

    boolean isServerBusy();
    double[] getTps();
    double getAverageTickTimeMs();
    String getMinecraftVersion();
    int getMaxPlayers();
    int getMainWorldViewDistance();
    String getMainWorldDifficulty();
    List<String> getPluginNames(List<String> disabledOut);
    List<PlayerSummary> getOnlinePlayers();
    PlayerSummary findExactPlayer(String name);
    void runOnMainThread(Runnable task);
    void sendPlainMessage(UUID playerId, String text);
    void sendClickableCommandMessage(UUID playerId, String text, String command);
    boolean sendPluginMessage(UUID playerId, String channel, byte[] data);
    void logWarning(String message);
    void scheduleSurveyTask(UUID playerId, java.util.function.BooleanSupplier shouldContinue,
                            java.util.function.Consumer<String> onComplete,
                            java.util.function.Consumer<String> onAbort);
    String buildServerSnapshot();
    String buildPlayerSnapshot(UUID playerId, String activityReport);
    Object buildStatsData(UUID playerId);
    Object buildGearData(UUID playerId);
    Object buildBlockData(UUID playerId, String blockName);
    String formatStatsText(UUID playerId);
    String formatGearText(UUID playerId);
    String formatItemsText(UUID playerId, String filter, int maxLen);
    String formatCoordsText(UUID playerId);
    String formatChestText(UUID playerId);
    String targetEntityOnly(UUID playerId);
    String targetBlockName(UUID playerId);
    String targetSignText(UUID playerId);
    int[] resolveSurveyOrigin(UUID playerId);
    boolean areSurveyChunksLoaded(UUID playerId);
}
