package ai.xyran;

import ai.xyran.bridge.adapter.LegacyPaper120Bridge;
import org.bukkit.plugin.java.JavaPlugin;

public final class Bridge extends JavaPlugin {
    private LegacyPaper120Bridge adapter;

    @Override
    public void onEnable() {
        adapter = new LegacyPaper120Bridge(this);
        adapter.enable();
    }

    @Override
    public void onDisable() {
        if (adapter != null) {
            adapter.disable();
            adapter = null;
        }
    }
}
