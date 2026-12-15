package ai.xyran;

import ai.xyran.bridge.adapter.ModernPaperBridge;
import ai.xyran.bridge.adapter.PaperBrigadierCommand;
import ai.xyran.bridge.common.BridgeCore;
import ai.xyran.common.protocol.ItemFilter;
import ai.xyran.common.protocol.LogSanitizer;
import java.util.Collection;
import java.util.List;
import java.util.Set;
import org.bukkit.plugin.java.JavaPlugin;

public final class Bridge extends JavaPlugin {
    private ModernPaperBridge adapter;

    @Override
    public void onEnable() {
        adapter = new ModernPaperBridge(this);
        adapter.enable(true);
        PaperBrigadierCommand.register(this, adapter);
    }

    @Override
    public void onDisable() {
        if (adapter != null) {
            adapter.disable();
            adapter = null;
        }
    }

    static boolean allowsTopic(Set<String> sharing, String topic) {
        return BridgeCore.allowsTopic(sharing, topic);
    }

    static String matchUniquePrefix(String query, Collection<String> onlineNames) {
        return BridgeCore.matchUniquePrefix(query, onlineNames);
    }

    static List<String> resolveFilter(String filter) {
        return ItemFilter.resolveFilter(filter);
    }

    static String sanitizeLogLine(String raw) {
        return LogSanitizer.sanitizeLogLine(raw);
    }

    static String formatLogs(String header, String tail, String filter, int maxLen) {
        return LogSanitizer.formatLogs(header, tail, filter, maxLen);
    }
}
