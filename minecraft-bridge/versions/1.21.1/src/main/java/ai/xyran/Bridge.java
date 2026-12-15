package ai.xyran;

import ai.xyran.bridge.adapter.ModernPaperBridge;
import java.util.List;
import org.bukkit.Bukkit;
import org.bukkit.command.Command;
import org.bukkit.command.CommandSender;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

public final class Bridge extends JavaPlugin {
    private ModernPaperBridge adapter;

    @Override
    public void onEnable() {
        adapter = new ModernPaperBridge(this);
        adapter.enable(false);
        Command xyranCmd = new Command("xyran", "Xyran AI bridge status", "/xyran", List.of()) {
            @Override
            public boolean execute(CommandSender sender, String commandLabel, String[] args) {
                if (sender instanceof Player p && (p.isOp() || p.hasPermission("xyran.use"))) {
                    adapter.core().onCommand(adapter.summarize(p), args);
                    return true;
                }
                return false;
            }
        };
        xyranCmd.setPermission("xyran.use");
        Bukkit.getCommandMap().register("xyranbridge", xyranCmd);
    }

    @Override
    public void onDisable() {
        if (adapter != null) {
            adapter.disable();
            adapter = null;
        }
    }
}
