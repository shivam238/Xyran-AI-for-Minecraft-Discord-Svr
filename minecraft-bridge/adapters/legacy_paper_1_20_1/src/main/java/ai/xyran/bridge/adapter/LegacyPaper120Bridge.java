package ai.xyran.bridge.adapter;

import ai.xyran.bridge.common.BridgeCore;
import ai.xyran.bridge.common.ServerAdapter;
import ai.xyran.common.protocol.ItemFilter;
import ai.xyran.common.protocol.ProtocolConstants;
import ai.xyran.common.shared.BuildSurvey;
import java.util.*;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.event.ClickEvent;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.*;
import org.bukkit.block.*;
import org.bukkit.block.sign.Side;
import org.bukkit.command.PluginCommand;
import org.bukkit.entity.*;
import org.bukkit.event.*;
import org.bukkit.event.block.*;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.*;
import org.bukkit.inventory.meta.*;
import org.bukkit.plugin.Plugin;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitRunnable;

/**
 * Legacy PaperMC 1.20.1 adapter using plugin.yml PluginCommand registration (Java 17).
 */
public final class LegacyPaper120Bridge implements ServerAdapter, Listener {
    private final JavaPlugin plugin;
    private final BridgeCore core;

    private static final class ItemData {
        final String item;
        final int count;
        final List<String> enchants;
        ItemData(String item, int count, List<String> enchants) {
            this.item = item; this.count = count; this.enchants = enchants;
        }
    }

    private static final class StatsData {
        final String kind;
        final String name;
        final double hearts;
        final double absorption;
        final int hunger;
        final int xpLevel;
        final int xpProgress;
        StatsData(String kind, String name, double hearts, double absorption, int hunger, int xpLevel, int xpProgress) {
            this.kind = kind; this.name = name; this.hearts = hearts; this.absorption = absorption;
            this.hunger = hunger; this.xpLevel = xpLevel; this.xpProgress = xpProgress;
        }
    }

    private static final class GearData {
        final String kind;
        final String name;
        final int slot;
        final ItemData hand;
        final ItemData offhand;
        final List<String> armor;
        GearData(String kind, String name, int slot, ItemData hand, ItemData offhand, List<String> armor) {
            this.kind = kind; this.name = name; this.slot = slot; this.hand = hand;
            this.offhand = offhand; this.armor = armor;
        }
    }

    private static final class BlockData {
        final String kind;
        final String name;
        final String block;
        BlockData(String kind, String name, String block) {
            this.kind = kind; this.name = name; this.block = block;
        }
    }

    public LegacyPaper120Bridge(JavaPlugin plugin) {
        this.plugin = plugin;
        this.core = new BridgeCore(this);
    }

    public void enable() {
        PluginCommand cmd = plugin.getCommand("xyran");
        if (cmd != null) {
            cmd.setExecutor((sender, command, label, args) -> {
                if (sender instanceof Player p && (p.isOp() || p.hasPermission("xyran.use"))) {
                    core.onCommand(summarize(p), args);
                    return true;
                }
                return false;
            });
        }
        Bukkit.getPluginManager().registerEvents(this, plugin);
        Bukkit.getMessenger().registerOutgoingPluginChannel(plugin, ProtocolConstants.VISION_CHANNEL);
        Bukkit.getMessenger().registerIncomingPluginChannel(
            plugin,
            ProtocolConstants.CAPABILITY_CHANNEL,
            (channel, player, message) -> core.onClientCapabilities(player.getUniqueId(), message)
        );
        core.start(plugin.getDataFolder().toPath());
    }

    public void disable() {
        core.stop();
    }

    public BridgeCore core() {
        return core;
    }

    public PlayerSummary summarize(Player p) {
        return new PlayerSummary(
            p.getUniqueId(),
            p.getName(),
            isVisible(p),
            p.isOp(),
            p.hasPermission("xyran.use")
        );
    }

    private static boolean isVisible(Player p) {
        return p.isOnline()
            && !p.hasMetadata("vanished")
            && p.getGameMode() != GameMode.SPECTATOR
            && p.getName().matches("[a-zA-Z0-9_]{1,16}");
    }

    private static String material(Material type) {
        return type.name().toLowerCase(Locale.ROOT);
    }

    private static boolean isStackEmpty(ItemStack stack) {
        return stack == null || stack.getType().isAir() || stack.getAmount() <= 0;
    }

    @Override public boolean isServerBusy() { return Bukkit.getAverageTickTime() > 45.0; }
    @Override public double[] getTps() { return Bukkit.getTPS(); }
    @Override public double getAverageTickTimeMs() { return Bukkit.getAverageTickTime(); }
    @Override public String getMinecraftVersion() { return Bukkit.getMinecraftVersion(); }
    @Override public int getMaxPlayers() { return Bukkit.getMaxPlayers(); }

    @Override
    public int getMainWorldViewDistance() {
        List<World> worlds = Bukkit.getWorlds();
        return worlds.isEmpty() ? Bukkit.getViewDistance() : worlds.get(0).getViewDistance();
    }

    @Override
    public String getMainWorldDifficulty() {
        List<World> worlds = Bukkit.getWorlds();
        return worlds.isEmpty() ? "normal" : worlds.get(0).getDifficulty().name().toLowerCase(Locale.ROOT);
    }

    @Override
    public List<String> getPluginNames(List<String> disabledOut) {
        List<String> enabled = new ArrayList<>();
        for (Plugin other : Bukkit.getPluginManager().getPlugins()) {
            if (other.isEnabled()) enabled.add(other.getName());
            else if (disabledOut != null) disabledOut.add(other.getName());
        }
        Collections.sort(enabled);
        if (disabledOut != null) Collections.sort(disabledOut);
        return enabled;
    }

    @Override
    public List<PlayerSummary> getOnlinePlayers() {
        List<PlayerSummary> out = new ArrayList<>();
        for (Player p : Bukkit.getOnlinePlayers()) out.add(summarize(p));
        return out;
    }

    @Override
    public PlayerSummary findExactPlayer(String name) {
        Player p = Bukkit.getPlayerExact(name);
        return p != null ? summarize(p) : null;
    }

    @Override
    public void runOnMainThread(Runnable task) {
        Bukkit.getScheduler().runTask(plugin, task);
    }

    @Override
    public void sendPlainMessage(UUID playerId, String text) {
        Player p = Bukkit.getPlayer(playerId);
        if (p != null) p.sendMessage(text);
    }

    @Override
    public void sendClickableCommandMessage(UUID playerId, String text, String command) {
        Player p = Bukkit.getPlayer(playerId);
        if (p != null) p.sendMessage(Component.text(text).clickEvent(ClickEvent.runCommand(command)));
    }

    @Override
    public boolean sendPluginMessage(UUID playerId, String channel, byte[] data) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null || !p.getListeningPluginChannels().contains(channel)) {
            return false;
        }
        p.sendPluginMessage(plugin, channel, data);
        return true;
    }

    @Override
    public void logWarning(String message) {
        plugin.getLogger().warning(message);
    }

    @Override
    public boolean areSurveyChunksLoaded(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return false;
        World world = p.getWorld();
        Location eye = p.getEyeLocation();
        for (int x = (eye.getBlockX() - 6) >> 4; x <= ((eye.getBlockX() + 6) >> 4); x++) {
            for (int z = (eye.getBlockZ() - 6) >> 4; z <= ((eye.getBlockZ() + 6) >> 4); z++) {
                if (!world.isChunkLoaded(x, z)) return false;
            }
        }
        return true;
    }

    @Override
    public int[] resolveSurveyOrigin(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return null;
        Block b = p.getTargetBlockExact(16);
        if (b == null) b = p.getLocation().getBlock();
        return new int[]{b.getX(), b.getY(), b.getZ()};
    }

    @Override
    public void scheduleSurveyTask(
        UUID playerId,
        BooleanSupplier shouldContinue,
        Consumer<String> onComplete,
        Consumer<String> onAbort
    ) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) {
            onAbort.accept("Player offline.");
            return;
        }
        World world = p.getWorld();
        Location eye = p.getEyeLocation();
        Block b = p.getTargetBlockExact(16);
        if (b == null) b = p.getLocation().getBlock();
        final int x = b.getX(), y = b.getY(), z = b.getZ();

        new BukkitRunnable() {
            final BuildSurvey scan = new BuildSurvey();

            @Override
            public void run() {
                try {
                    if (!shouldContinue.getAsBoolean() || !p.isOnline() || p.getWorld() != world
                        || p.getLocation().distanceSquared(eye) > 100) {
                        cancel();
                        onAbort.accept("Survey ruka, wahin rehke dobara pooch.");
                        return;
                    }
                    long start = System.nanoTime();
                    for (int n = 0; n < 96 && scan.cursor < BuildSurvey.VOLUME; n++) {
                        int bx = x + scan.dx(), by = y + scan.dy(), bz = z + scan.dz();
                        if (by < world.getMinHeight() || by >= world.getMaxHeight() || !world.isChunkLoaded(bx >> 4, bz >> 4)) {
                            scan.add(null);
                        } else {
                            Material type = world.getBlockAt(bx, by, bz).getType();
                            scan.add(type.isAir() ? "" : material(type));
                        }
                        if (System.nanoTime() - start >= 500_000L) break;
                    }
                    if (scan.cursor == BuildSurvey.VOLUME) {
                        cancel();
                        onComplete.accept(scan.report());
                    }
                } catch (RuntimeException error) {
                    cancel();
                    onAbort.accept("Survey failed.");
                    throw error;
                }
            }
        }.runTaskTimer(plugin, 1, 1);
    }

    @Override
    public String buildServerSnapshot() {
        StringJoiner out = new StringJoiner("; ");
        int count = 0;
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!core.shares(summarize(p), "snapshot")) continue;
            Location pos = p.getLocation();
            BridgeCore.Session s = core.session(p.getUniqueId());
            String hand = describe(p.getInventory().getItemInMainHand());
            String entry = String.format(Locale.ROOT,
                "%s: %s %d %d %d, %.1f hearts, food %d/20, hand %s, nearby (%s), %s",
                p.getName(), p.getWorld().getName(), pos.getBlockX(), pos.getBlockY(), pos.getBlockZ(),
                p.getHealth() / 2, p.getFoodLevel(), hand, nearbyMobs(p), s.activity.report(BridgeCore.nowMs() / 1000L));
            if (out.length() + entry.length() > 620 || ++count > 10) break;
            out.add(entry);
        }
        return count == 0 ? "Abhi server pe koi online nahi hai." : out.toString();
    }

    @Override
    public String buildPlayerSnapshot(UUID playerId, String activityReport) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return "Player unavailable.";
        Location loc = p.getLocation();
        World w = p.getWorld();
        Block standing = loc.getBlock();
        String biome = standing.getBiome().getKey().getKey();
        String time = w.isDayTime() ? "day" : "night";
        String weather = w.hasStorm() ? "storm" : "clear";
        String target = targetSummary(p);
        String nearby = nearbyMobs(p);
        String inv = items(inventoryWithOffhand(p), null, 450);
        return String.format(Locale.ROOT,
            "%s (this speaker): %s %d %d %d (biome %s, skyLight %d, blockLight %d, %s, %s); %s; %s; slot %d; lookingAt: %s; nearby: %s; %s; inv: %s",
            p.getName(), w.getName(), loc.getBlockX(), loc.getBlockY(), loc.getBlockZ(),
            biome, standing.getLightFromSky(), standing.getLightFromBlocks(), time, weather,
            stats(p), gear(p), p.getInventory().getHeldItemSlot() + 1,
            target, nearby, activityReport, inv);
    }

    @Override
    public Object buildStatsData(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return null;
        return new StatsData("stats", p.getName(),
            Math.round(p.getHealth() * 50.0) / 100.0,
            Math.round(p.getAbsorptionAmount() * 50.0) / 100.0,
            p.getFoodLevel(), p.getLevel(), Math.round(p.getExp() * 100));
    }

    @Override
    public Object buildGearData(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return null;
        PlayerInventory inv = p.getInventory();
        List<String> armor = new ArrayList<>();
        for (ItemStack stack : inv.getArmorContents()) if (!isStackEmpty(stack)) armor.add(material(stack.getType()));
        return new GearData("gear", p.getName(), inv.getHeldItemSlot() + 1,
            itemData(inv.getItemInMainHand()), itemData(inv.getItemInOffHand()), armor);
    }

    @Override
    public Object buildBlockData(UUID playerId, String blockName) {
        Player p = Bukkit.getPlayer(playerId);
        return p == null ? null : new BlockData("block", p.getName(), blockName == null ? "" : blockName);
    }

    @Override public String formatStatsText(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        return p == null ? "" : stats(p);
    }

    @Override public String formatGearText(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        return p == null ? "" : gear(p);
    }

    @Override public String formatItemsText(UUID playerId, String filter, int maxLen) {
        Player p = Bukkit.getPlayer(playerId);
        return p == null ? "" : items(inventoryWithOffhand(p), filter, maxLen);
    }

    @Override public String formatCoordsText(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return "";
        Location pos = p.getLocation();
        return "Coords: " + p.getWorld().getName() + " " + pos.getBlockX() + " " + pos.getBlockY() + " " + pos.getBlockZ();
    }

    @Override public String formatChestText(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return "";
        Block b = p.getTargetBlockExact(5);
        if (b == null) return "Kisi chest ki taraf 5 blocks ke andar dekh kar pooch.";
        if (b.getType() == Material.ENDER_CHEST) return "Ender chest: " + items(p.getEnderChest().getStorageContents(), null, 320);
        if (b.getState() instanceof Container container) return "Chest: " + items(container.getInventory().getStorageContents(), null, 320);
        return "Saamne chest nahi hai (" + material(b.getType()) + " hai).";
    }

    @Override public String targetEntityOnly(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        if (p == null) return null;
        Location eye = p.getEyeLocation();
        var hit = p.getWorld().rayTraceEntities(eye, eye.getDirection(), 24, 0.5,
            e -> e != p && e instanceof LivingEntity && (!(e instanceof Player op) || core.shares(summarize(op), "online")));
        if (hit == null || hit.getHitEntity() == null) return null;
        Entity e = hit.getHitEntity();
        String name = e instanceof Player pl ? pl.getName() : e.getType().name().toLowerCase(Locale.ROOT);
        String custom = "";
        if (!(e instanceof Player) && e.customName() != null) {
            String rawCustom = PlainTextComponentSerializer.plainText().serialize(e.customName())
                .replaceAll("[\\r\\n\\]]+", " ").trim();
            if (!rawCustom.isEmpty()) custom = " [named: " + rawCustom.substring(0, Math.min(rawCustom.length(), 48)) + "]";
        }
        int dist = (int) Math.round(e.getLocation().distance(eye));
        return "Entity: " + name + custom + " (" + dist + "m)";
    }

    @Override public String targetBlockName(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        return p == null ? null : targetBlockName(p);
    }

    @Override public String targetSignText(UUID playerId) {
        Player p = Bukkit.getPlayer(playerId);
        return p == null ? null : targetSignText(p);
    }

    private String targetSummary(Player p) {
        Location eye = p.getEyeLocation();
        var hit = p.getWorld().rayTraceEntities(eye, eye.getDirection(), 24, 0.5,
            e -> e != p && e instanceof LivingEntity && (!(e instanceof Player op) || core.shares(summarize(op), "online")));
        String block = targetBlockName(p);
        if (hit != null && hit.getHitEntity() != null) {
            Entity e = hit.getHitEntity();
            String name = e instanceof Player pl ? pl.getName() : e.getType().name().toLowerCase(Locale.ROOT);
            int dist = (int) Math.round(e.getLocation().distance(eye));
            return name + " (" + dist + "m)" + (block != null ? ", block " + block : "");
        }
        return block == null ? "none" : block;
    }

    private String nearbyMobs(Player p) {
        StringJoiner out = new StringJoiner(", ");
        Location loc = p.getLocation();
        p.getNearbyEntities(16, 8, 16).stream()
            .filter(e -> e != p && e instanceof LivingEntity && (!(e instanceof Player op) || core.shares(summarize(op), "online")))
            .sorted(java.util.Comparator.comparingDouble(e -> e.getLocation().distanceSquared(loc)))
            .limit(5)
            .forEach(e -> {
                String name = e instanceof Player pl ? pl.getName() : e.getType().name().toLowerCase(Locale.ROOT);
                out.add(name + " " + Math.round(e.getLocation().distance(loc)) + "m");
            });
        return out.length() == 0 ? "none" : out.toString();
    }

    private static String targetBlockName(Player p) {
        World world = p.getWorld();
        Location eye = p.getEyeLocation();
        var dir = eye.getDirection().normalize().multiply(0.5);
        var pos = eye.toVector();
        for (int i = 0; i < 64; i++) {
            pos.add(dir);
            int bx = pos.getBlockX(), by = pos.getBlockY(), bz = pos.getBlockZ();
            if (by < world.getMinHeight() || by >= world.getMaxHeight()) break;
            if (!world.isChunkLoaded(bx >> 4, bz >> 4)) return null;
            Block b = world.getBlockAt(bx, by, bz);
            if (!b.getType().isAir() && !b.isLiquid()) return material(b.getType());
        }
        return null;
    }

    private static String targetSignText(Player p) {
        World world = p.getWorld();
        Location eye = p.getEyeLocation();
        var dir = eye.getDirection().normalize().multiply(0.5);
        var pos = eye.toVector();
        for (int i = 0; i < 64; i++) {
            pos.add(dir);
            int bx = pos.getBlockX(), by = pos.getBlockY(), bz = pos.getBlockZ();
            if (by < world.getMinHeight() || by >= world.getMaxHeight()) break;
            if (!world.isChunkLoaded(bx >> 4, bz >> 4)) return null;
            Block b = world.getBlockAt(bx, by, bz);
            if (!b.getType().isAir() && !b.isLiquid()) {
                if (b.getState() instanceof Sign sign) {
                    var ser = PlainTextComponentSerializer.plainText();
                    List<String> lines = new ArrayList<>();
                    for (var line : sign.getSide(Side.FRONT).lines()) {
                        String s = ser.serialize(line).replaceAll("[\\r\\n\"]+", " ").trim();
                        if (!s.isEmpty()) lines.add(s);
                    }
                    if (lines.isEmpty()) {
                        for (var line : sign.getSide(Side.BACK).lines()) {
                            String s = ser.serialize(line).replaceAll("[\\r\\n\"]+", " ").trim();
                            if (!s.isEmpty()) lines.add(s);
                        }
                    }
                    if (!lines.isEmpty()) {
                        String joined = String.join(" | ", lines);
                        return joined.substring(0, Math.min(joined.length(), 160));
                    }
                }
                return null;
            }
        }
        return null;
    }

    private static String stats(Player p) {
        return String.format(Locale.ROOT, "%.2f hearts + %.2f absorption, hunger %d/20, XP level %d (%d%%).",
            p.getHealth() / 2, p.getAbsorptionAmount() / 2, p.getFoodLevel(), p.getLevel(), Math.round(p.getExp() * 100));
    }

    private static String gear(Player p) {
        PlayerInventory inv = p.getInventory();
        StringJoiner armor = new StringJoiner(", ");
        for (ItemStack stack : inv.getArmorContents()) if (!isStackEmpty(stack)) armor.add(material(stack.getType()));
        return "Armour: " + (armor.length() == 0 ? "none" : armor) + ". Hand: " + describe(inv.getItemInMainHand())
            + ". Offhand: " + material(inv.getItemInOffHand().getType()) + ".";
    }

    private static ItemData itemData(ItemStack stack) {
        if (isStackEmpty(stack)) return new ItemData("empty", 0, List.of());
        List<String> enchants = new ArrayList<>();
        stack.getEnchantments().entrySet().stream().limit(6).forEach(e -> {
            String name = e.getKey().getKey().getKey();
            if (name.matches("[a-z0-9_]{1,32}")) enchants.add(name + " " + e.getValue());
        });
        return new ItemData(material(stack.getType()), stack.getAmount(), enchants);
    }

    private static String describe(ItemStack stack) {
        if (isStackEmpty(stack)) return "empty";
        StringJoiner list = new StringJoiner(", ");
        stack.getEnchantments().entrySet().stream().limit(6).forEach(e -> {
            String name = e.getKey().getKey().getKey();
            if (name.matches("[a-z0-9_]{1,32}")) list.add(name + " " + e.getValue());
        });
        return material(stack.getType()) + " x" + stack.getAmount() + (list.length() > 0 ? " (" + list + ")" : "");
    }

    private static ItemStack[] inventoryWithOffhand(Player p) {
        ItemStack[] storage = p.getInventory().getStorageContents();
        ItemStack offhand = p.getInventory().getItemInOffHand();
        if (isStackEmpty(offhand)) return storage;
        ItemStack[] combined = Arrays.copyOf(storage, storage.length + 1);
        combined[storage.length] = offhand;
        return combined;
    }

    private static void addStack(Map<String, Integer> totals, ItemStack item, int depth) {
        if (isStackEmpty(item)) return;
        totals.merge(material(item.getType()), item.getAmount(), Integer::sum);
        if (depth >= 2 || !item.hasItemMeta()) return;
        ItemMeta meta = item.getItemMeta();
        if (meta instanceof BlockStateMeta bsm && bsm.getBlockState() instanceof Container container) {
            for (ItemStack nested : container.getInventory().getContents()) addStack(totals, nested, depth + 1);
        } else if (meta instanceof BundleMeta bundle) {
            for (ItemStack nested : bundle.getItems()) addStack(totals, nested, depth + 1);
        }
    }

    private static String items(ItemStack[] stacks, String filter, int maxLen) {
        Map<String, Integer> totals = new TreeMap<>();
        for (ItemStack item : stacks) addStack(totals, item, 0);
        if (filter != null) {
            List<String> candidates = ItemFilter.resolveFilter(filter);
            List<String> valid = new ArrayList<>();
            for (String name : candidates) {
                try {
                    if (Material.valueOf(name.toUpperCase(Locale.ROOT)).isItem()) valid.add(name);
                } catch (IllegalArgumentException ignored) {}
            }
            if (valid.isEmpty()) return "Unknown item ID.";
            if (valid.size() == 1) {
                String name = valid.get(0);
                return name + " x" + totals.getOrDefault(name, 0);
            }
            StringJoiner hits = new StringJoiner(", ");
            for (String name : valid) {
                int count = totals.getOrDefault(name, 0);
                if (count > 0) hits.add(name + " x" + count);
            }
            return hits.length() > 0 ? hits.toString() : valid.get(0) + " x0";
        }
        if (totals.isEmpty()) return "Empty.";
        StringJoiner result = new StringJoiner(", ");
        for (var e : totals.entrySet()) {
            if (result.length() > maxLen) { result.add("more items..."); break; }
            result.add(e.getKey() + " x" + e.getValue());
        }
        return result.toString();
    }

    @EventHandler
    public void onJoin(PlayerJoinEvent event) {
        core.onPlayerJoin(event.getPlayer().getUniqueId());
    }

    @EventHandler
    public void onRegisterChannel(org.bukkit.event.player.PlayerRegisterChannelEvent event) {
        if (ProtocolConstants.VISION_CHANNEL.equals(event.getChannel())) {
            core.onVisionChannelRegistered(summarize(event.getPlayer()));
        }
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void onChat(org.bukkit.event.player.AsyncPlayerChatEvent event) {
        core.onPlayerChatQuestion(event.getPlayer().getUniqueId(), event.getMessage());
    }

    @EventHandler
    public void onQuit(PlayerQuitEvent event) {
        core.onPlayerQuit(event.getPlayer().getUniqueId());
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void broken(BlockBreakEvent e) {
        core.recordBlockBreak(e.getPlayer().getUniqueId(), material(e.getBlock().getType()));
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void placed(BlockPlaceEvent e) {
        core.recordBlockPlace(e.getPlayer().getUniqueId(), material(e.getBlockPlaced().getType()));
    }

    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void hit(EntityDamageByEntityEvent e) {
        if (e.getDamager() instanceof Player p && e.getFinalDamage() > 0) {
            core.recordHit(p.getUniqueId());
        }
    }
}
