package ai.xyran;

import ai.xyran.bridge.adapter.ModernPaperBridge;
import ai.xyran.bridge.adapter.PaperBrigadierCommand;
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
}
