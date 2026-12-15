package ai.xyran.bridge.adapter;

import io.papermc.paper.command.brigadier.BasicCommand;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;

/**
 * Registers the Paper Brigadier /xyran command (Paper 1.21.4+).
 */
public final class PaperBrigadierCommand {
    private PaperBrigadierCommand() {}

    public static void register(JavaPlugin plugin, ModernPaperBridge adapter) {
        plugin.registerCommand("xyran", "Xyran AI bridge status", new BasicCommand() {
            @Override
            public String permission() {
                return "xyran.use";
            }

            @Override
            public void execute(CommandSourceStack source, String[] args) {
                if (source.getSender() instanceof Player p && (p.isOp() || p.hasPermission("xyran.use"))) {
                    adapter.core().onCommand(adapter.summarize(p), args);
                }
            }
        });
    }
}
