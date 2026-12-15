package ai.xyran;

import io.papermc.paper.command.brigadier.BasicCommand;
import io.papermc.paper.command.brigadier.CommandSourceStack;
import net.kyori.adventure.text.serializer.plain.PlainTextComponentSerializer;
import org.bukkit.block.sign.Side;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.*;
import org.bukkit.*;
import org.bukkit.block.*;
import org.bukkit.entity.*;
import org.bukkit.event.*;
import org.bukkit.event.block.*;
import org.bukkit.event.entity.EntityDamageByEntityEvent;
import org.bukkit.event.player.PlayerJoinEvent;
import org.bukkit.event.player.PlayerQuitEvent;
import org.bukkit.inventory.*;
import org.bukkit.inventory.meta.*;
import org.bukkit.plugin.java.JavaPlugin;
import org.bukkit.scheduler.BukkitRunnable;

public final class Bridge extends JavaPlugin implements Listener {
    private static final class Session {
        final Activity activity = new Activity();
        final Set<String> sharing = new HashSet<>();
        String sample;
        long sampleAt;
    }

    private final Map<UUID, Session> sessions = new HashMap<>();
    private final ExecutorService logIo = Executors.newSingleThreadExecutor(
        Thread.ofPlatform().daemon().name("Xyran-Log").factory());
    private Link link;
    private String origin = "";
    private volatile String visionKey = "";
    private boolean scanning;
    private long nextScan;

    private static long now() { return System.nanoTime() / 1_000_000L; }
    private Session session(Player p) {
        return sessions.computeIfAbsent(p.getUniqueId(), id -> new Session());
    }
    private static String material(Material type) { return type.name().toLowerCase(Locale.ROOT); }
    private static boolean busy() { return Bukkit.getAverageTickTime() >= 42 || Bukkit.getTPS()[0] < 18.5; }
    private static boolean visible(Player p) {
        return p.isOnline() && !p.hasMetadata("vanished") &&
            p.getGameMode() != GameMode.SPECTATOR &&
            p.getName().matches("[a-zA-Z0-9_]{1,16}");
    }

    private static final List<String> TOPICS = List.of("online","stats","activity","gear","items","build","block","coords","chest");
    static boolean allowsTopic(Set<String> sharing, String topic) {
        if (sharing == null || topic == null) return false;
        if (topic.equals("snapshot")) return sharing.containsAll(TOPICS);
        return TOPICS.contains(topic) && sharing.contains(topic);
    }
    private boolean shares(Player player, String topic) {
        var s = sessions.get(player.getUniqueId());
        return visible(player) && player.hasPermission("xyran.use") && s != null &&
            allowsTopic(s.sharing, topic);
    }
    private void sharingMenu(Player p, String[] args) {
        var selected = session(p).sharing;
        if (args.length == 2 && args[0].equalsIgnoreCase("share")) {
            String topic = args[1].toLowerCase(Locale.ROOT);
            if (topic.equals("off")) selected.clear();
            else if (TOPICS.contains(topic) && !selected.remove(topic)) selected.add(topic);
        }
        p.sendMessage("Xyran sharing · click a topic to allow public replies until logout:");
        for (String topic : TOPICS) p.sendMessage(net.kyori.adventure.text.Component.text(
            topic+" "+(selected.contains(topic)?"ON":"OFF")).clickEvent(
            net.kyori.adventure.text.event.ClickEvent.runCommand("/xyran share "+topic)));
        p.sendMessage(net.kyori.adventure.text.Component.text("Turn all off").clickEvent(
            net.kyori.adventure.text.event.ClickEvent.runCommand("/xyran share off")));
    }

    static String matchUniquePrefix(String query, Collection<String> onlineNames) {
        if (query == null || query.length() < 4) return null;
        String lower = query.toLowerCase(Locale.ROOT);
        String match = null;
        for (String name : onlineNames) {
            if (name.equalsIgnoreCase(query)) return name;
            if (name.toLowerCase(Locale.ROOT).startsWith(lower)) {
                if (match != null) return null;
                match = name;
            }
        }
        return match;
    }

    private static Player findVisiblePlayer(String name) {
        Player exact = Bukkit.getPlayerExact(name);
        if (exact != null && visible(exact)) return exact;
        List<Player> visiblePlayers = new ArrayList<>();
        for (Player p : Bukkit.getOnlinePlayers()) if (visible(p)) visiblePlayers.add(p);
        String resolved = matchUniquePrefix(
            name,
            visiblePlayers.stream().map(Player::getName).toList());
        if (resolved == null) return null;
        for (Player p : visiblePlayers)
            if (p.getName().equals(resolved)) return p;
        return null;
    }

    @Override public void onEnable() {
        registerCommand("xyran", "Xyran AI bridge status", new BasicCommand() {
            @Override public String permission() { return "xyran.use"; }
            @Override public void execute(CommandSourceStack source, String[] args) {
                if (source.getSender() instanceof Player p && (p.isOp() || p.hasPermission("xyran.use"))) {
                    if (args.length == 1 && args[0].equalsIgnoreCase("vision")) { grant(p); return; }
                    if (args.length == 1 && args[0].equalsIgnoreCase("status")) {
                        var active = session(p).sharing;
                        p.sendMessage("Xyran AI cloud link: " + (link != null && link.online() ? "connected" : "offline"));
                        p.sendMessage("Vision: " + (!visionKey.isEmpty() && !origin.isEmpty() ? "configured (/xyran vision)" : "unavailable"));
                        p.sendMessage("Shared topics (" + active.size() + "/" + TOPICS.size() + "): " + (active.isEmpty() ? "none" : String.join(", ", active)));
                        return;
                    }
                    sharingMenu(p,args);
                    p.sendMessage("For one Vision question, type /xyran vision.");
                    p.sendMessage("Xyran cloud link: " + (link != null && link.online() ? "connected" : "offline"));
                }
            }
        });
        Bukkit.getPluginManager().registerEvents(this, this);
        Bukkit.getMessenger().registerOutgoingPluginChannel(this, "xyran:vision_key");
        try {
            String vk = Files.readString(getDataFolder().toPath().resolve("vision.key")).strip();
            if (vk.matches("[0-9a-f]{64}")) visionKey = vk;
        } catch (IOException ignored) { /* vision key sync optional */ }
        String key = "";
        try { key = Files.readString(getDataFolder().toPath().resolve("bridge.key")).strip(); }
        catch (IOException ignored) { /* local mode only */ }
        try {
            String candidate = Files.readString(getDataFolder().toPath().resolve("origin")).strip();
            if (candidate.matches("https://xyran-[a-f0-9]{32}[.][a-z0-9-]+[.]workers[.]dev")) origin = candidate;
        } catch (IOException ignored) { }
        if (!origin.isEmpty() && key.matches("[0-9a-f]{64}")) {
            link = new Link(java.net.URI.create("wss" + origin.substring(5) + "/paper/v1"), key, job -> {
                long received = now();
                Bukkit.getScheduler().runTask(this, () -> {
                    if (link != null && now() - received < 2500) handleJob(job);
                });
            });
        } else getLogger().warning("Local mode only. Missing or invalid bridge.key.");
    }

    @Override public void onDisable() {
        if (link != null) link.close();
        link = null;
        logIo.shutdownNow();
        sessions.clear();
    }

    private record ItemData(String item, int count, List<String> enchants) {}
    private record StatsData(String kind, String name, double hearts, double absorption, int hunger, int xpLevel, int xpProgress) {}
    private record GearData(String kind, String name, int slot, ItemData hand, ItemData offhand, List<String> armor) {}
    private record BlockData(String kind, String name, String block) {}

    private void handleJob(Link.Job j) {
        if (j.kind().equals("logs")) {
            if (!j.name().isEmpty()) {
                Player caller = Bukkit.getPlayerExact(j.name());
                if (caller == null || !visible(caller) || !caller.isOp()) {
                    link.reply(j, "Server console aur logs sirf OP admin hi dekh sakta hai.", null);
                    return;
                }
            }
            double[] tps = Bukkit.getTPS();
            double mspt = Bukkit.getAverageTickTime();
            Runtime rt = Runtime.getRuntime();
            long usedMb = (rt.totalMemory() - rt.freeMemory()) / (1024 * 1024);
            long maxMb = rt.maxMemory() / (1024 * 1024);
            int pluginCount = 0;
            StringJoiner pluginNames = new StringJoiner(", ");
            StringJoiner disabledNames = new StringJoiner(", ");
            for (var pl : Bukkit.getPluginManager().getPlugins()) {
                pluginCount++;
                pluginNames.add(pl.getName());
                if (!pl.isEnabled()) disabledNames.add(pl.getName());
            }
            int onlineCount = 0;
            for (Player op : Bukkit.getOnlinePlayers()) if (visible(op)) onlineCount++;
            World mainWorld = Bukkit.getWorlds().isEmpty() ? null : Bukkit.getWorlds().get(0);
            String worldInfo = mainWorld == null ? "" : String.format(Locale.ROOT,
                ", View %d, %s", mainWorld.getViewDistance(),
                mainWorld.getDifficulty().name().toLowerCase(Locale.ROOT));
            String header = String.format(Locale.ROOT,
                "MC %s, TPS %.1f/%.1f, MSPT %.1f ms, RAM %d/%dMB, Online %d/%d%s, Plugins (%d): %s%s",
                Bukkit.getMinecraftVersion(),
                Math.min(20.0, tps[0]), Math.min(20.0, tps[1]), mspt, usedMb, maxMb,
                onlineCount, Bukkit.getMaxPlayers(), worldInfo,
                pluginCount, pluginNames,
                disabledNames.length() > 0 ? " (disabled: " + disabledNames + ")" : "");
            String filter = j.item();
            Path logPath = Path.of("logs", "latest.log");
            logIo.execute(() -> {
                String tail = readTail(logPath, 16384);
                String report = formatLogs(header, tail, filter, 1250);
                if (link != null) link.reply(j, report, null);
            });
            return;
        }
        if (busy()) { link.reply(j, "Server busy hai. Thodi der baad pooch.", null); return; }
        if (j.kind().equals("online")) {
            if (Bukkit.getOnlinePlayers().isEmpty()) {
                link.reply(j, "Abhi server pe koi online nahi hai.", null);
                return;
            }
            List<String> names = Bukkit.getOnlinePlayers().stream().filter(p -> shares(p,"online"))
                .map(Player::getName).sorted().limit(20).toList();
            link.reply(j, names.isEmpty() ? "Abhi server pe koi online nahi hai." : "Online (" + names.size() + "): " + String.join(", ", names), null);
            return;
        }
        if (j.kind().equals("snapshot") && j.name().isEmpty()) {
            link.reply(j, serverSnapshot(), null);
            return;
        }
        Player p = findVisiblePlayer(j.name());
        if (p == null || !shares(p,j.kind())) {
            link.reply(j, "Player unavailable or sharing disabled.", null);
            return;
        }
        var s = session(p);
        if (j.kind().equals("build")) {
            if (s.sample != null && now() - s.sampleAt < 60000) {
                link.reply(j, p.getName() + ": Recent sample (" + (now() - s.sampleAt) / 1000 + "s ago): " + s.sample, null);
                return;
            }
            if (!startAutoSurvey(p, s, j))
                link.reply(j, p.getName() + ": Survey cooldown pe hai, thodi der baad pooch.", null);
            return;
        }
        if (j.kind().equals("snapshot")) {
            link.reply(j, playerSnapshot(p, s), null);
            return;
        }
        String blockName = j.kind().equals("block") ? targetBlockName(p) : null;
        String signText = j.kind().equals("block") && blockName != null ? targetSignText(p) : null;
        String entityHit = j.kind().equals("block") ? targetEntityOnly(p) : null;
        Object data = switch (j.kind()) {
            case "stats" -> new StatsData("stats", p.getName(),
                Math.round(p.getHealth() * 50.0) / 100.0,
                Math.round(p.getAbsorptionAmount() * 50.0) / 100.0,
                p.getFoodLevel(), p.getLevel(), Math.round(p.getExp() * 100));
            case "gear" -> gearData(p);
            case "block" -> (entityHit != null || signText != null) ? null : new BlockData("block", p.getName(), blockName == null ? "" : blockName);
            default -> null;
        };
        String value = switch (j.kind()) {
            case "stats" -> stats(p);
            case "gear" -> gear(p);
            case "activity" -> s.activity.report(now() / 1000);
            case "items" -> items(inventoryWithOffhand(p), j.item(), 850);
            case "block" -> entityHit != null ? entityHit : (blockName == null ? "Koi block 32 blocks ke andar target nahi hai." : (signText != null ? "Target: " + blockName + " | Sign: \"" + signText + "\"" : "Target: " + blockName));
            case "coords" -> coordsText(p);
            case "chest" -> targetChestText(p);
            default -> "Unknown query.";
        };
        link.reply(j, p.getName() + ": " + value, data);
    }

    private String serverSnapshot() {
        StringJoiner out = new StringJoiner("; ");
        int count = 0;
        for (Player p : Bukkit.getOnlinePlayers()) {
            if (!shares(p,"snapshot")) continue;
            var pos = p.getLocation();
            var s = session(p);
            String hand = describe(p.getInventory().getItemInMainHand());
            String entry = String.format(Locale.ROOT, "%s: %s %d %d %d, %.1f hearts, food %d/20, hand %s, nearby (%s), %s",
                p.getName(), p.getWorld().getName(), pos.getBlockX(), pos.getBlockY(), pos.getBlockZ(),
                p.getHealth() / 2, p.getFoodLevel(), hand, nearbyMobs(p), s.activity.report(now() / 1000));
            if (out.length() + entry.length() > 620 || ++count > 10) break;
            out.add(entry);
        }
        return count == 0 ? "Abhi server pe koi online nahi hai." : out.toString();
    }

    private String playerSnapshot(Player p, Session s) {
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
            target, nearby, s.activity.report(now() / 1000), inv);
    }

    private String targetEntityOnly(Player p) {
        Location eye = p.getEyeLocation();
        var hit = p.getWorld().rayTraceEntities(eye, eye.getDirection(), 24, 0.5,
            e -> e != p && e instanceof LivingEntity && (!(e instanceof Player op) || shares(op,"online")));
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

    private String targetSummary(Player p) {
        Location eye = p.getEyeLocation();
        World world = p.getWorld();
        var hit = world.rayTraceEntities(eye, eye.getDirection(), 24, 0.5,
            e -> e != p && e instanceof LivingEntity && (!(e instanceof Player op) || shares(op,"online")));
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
            .filter(e -> e != p && e instanceof LivingEntity && (!(e instanceof Player op) || shares(op,"online")))
            .sorted(java.util.Comparator.comparingDouble(e -> e.getLocation().distanceSquared(loc)))
            .limit(5)
            .forEach(e -> {
                String name = e instanceof Player pl ? pl.getName() : e.getType().name().toLowerCase(Locale.ROOT);
                out.add(name + " " + Math.round(e.getLocation().distance(loc)) + "m");
            });
        return out.length() == 0 ? "none" : out.toString();
    }

    private static String coordsText(Player p) {
        var pos = p.getLocation();
        return "Coords: " + p.getWorld().getName() + " " + pos.getBlockX() + " " + pos.getBlockY() + " " + pos.getBlockZ();
    }

    private static String targetChestText(Player p) {
        Block b = p.getTargetBlockExact(5);
        if (b == null) return "Kisi chest ki taraf 5 blocks ke andar dekh kar pooch.";
        if (b.getType() == Material.ENDER_CHEST) return "Ender chest: " + items(p.getEnderChest().getStorageContents(), null, 320);
        if (b.getState() instanceof Container container) return "Chest: " + items(container.getInventory().getStorageContents(), null, 320);
        return "Saamne chest nahi hai (" + material(b.getType()) + " hai).";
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

    private boolean startAutoSurvey(Player p, Session s, Link.Job j) {
        World world = p.getWorld();
        Location eye = p.getEyeLocation();
        for (int x = (eye.getBlockX() - 6) >> 4; x <= ((eye.getBlockX() + 6) >> 4); x++)
            for (int z = (eye.getBlockZ() - 6) >> 4; z <= ((eye.getBlockZ() + 6) >> 4); z++)
                if (!world.isChunkLoaded(x, z)) return false;
        if (scanning || (nextScan != 0 && now() < nextScan)) return false;
        Block b = p.getTargetBlockExact(16);
        if (b == null) b = p.getLocation().getBlock();
        int x = b.getX(), y = b.getY(), z = b.getZ();
        scanning = true;
        nextScan = now() + 10000;
        new BukkitRunnable() {
            final Survey scan = new Survey();
            @Override public void run() {
                try {
                    if (!shares(p,"build") || p.getWorld() != world || busy() || p.getLocation().distanceSquared(eye) > 100) {
                        cancel();
                        if (link != null) link.reply(j, p.getName() + ": Survey ruka, wahin rehke dobara pooch.", null);
                        return;
                    }
                    long start = System.nanoTime();
                    for (int n = 0; n < 96 && scan.cursor < Survey.VOLUME; n++) {
                        int bx = x + scan.dx(), by = y + scan.dy(), bz = z + scan.dz();
                        if (by < world.getMinHeight() || by >= world.getMaxHeight() || !world.isChunkLoaded(bx >> 4, bz >> 4)) scan.add(null);
                        else {
                            Material type = world.getBlockAt(bx, by, bz).getType();
                            scan.add(type.isAir() ? "" : material(type));
                        }
                        if (System.nanoTime() - start >= 500_000L) break;
                    }
                    if (scan.cursor == Survey.VOLUME) {
                        cancel();
                        s.sample = scan.report();
                        s.sampleAt = now();
                        if (link != null) link.reply(j, p.getName() + ": " + s.sample, null);
                    }
                } catch (RuntimeException error) { cancel(); throw error; }
                finally { if (isCancelled()) scanning = false; }
            }
        }.runTaskTimer(this, 1, 1);
        return true;
    }

    private static String stats(Player p) {
        return String.format(Locale.ROOT, "%.2f hearts + %.2f absorption, hunger %d/20, XP level %d (%d%%).",
            p.getHealth() / 2, p.getAbsorptionAmount() / 2, p.getFoodLevel(), p.getLevel(), Math.round(p.getExp() * 100));
    }

    private static String gear(Player p) {
        var inv = p.getInventory();
        StringJoiner armor = new StringJoiner(", ");
        for (ItemStack stack : inv.getArmorContents()) if (stack != null && !stack.isEmpty()) armor.add(material(stack.getType()));
        return "Armour: " + (armor.length() == 0 ? "none" : armor) + ". Hand: " + describe(inv.getItemInMainHand()) +
            ". Offhand: " + material(inv.getItemInOffHand().getType()) + ".";
    }

    private static ItemData itemData(ItemStack stack) {
        if (stack == null || stack.isEmpty()) return new ItemData("empty", 0, List.of());
        List<String> enchants = new ArrayList<>();
        stack.getEnchantments().entrySet().stream().limit(6).forEach(e -> {
            String name = e.getKey().getKey().getKey();
            if (name.matches("[a-z0-9_]{1,32}")) enchants.add(name + " " + e.getValue());
        });
        return new ItemData(material(stack.getType()), stack.getAmount(), enchants);
    }

    private static GearData gearData(Player p) {
        var inv = p.getInventory();
        List<String> armor = new ArrayList<>();
        for (ItemStack stack : inv.getArmorContents()) if (stack != null && !stack.isEmpty()) armor.add(material(stack.getType()));
        return new GearData("gear", p.getName(), inv.getHeldItemSlot() + 1,
            itemData(inv.getItemInMainHand()), itemData(inv.getItemInOffHand()), armor);
    }

    private static String describe(ItemStack stack) {
        if (stack.isEmpty()) return "empty";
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
        if (offhand == null || offhand.isEmpty()) return storage;
        ItemStack[] combined = Arrays.copyOf(storage, storage.length + 1);
        combined[storage.length] = offhand;
        return combined;
    }

    private static void addStack(Map<String, Integer> totals, ItemStack item, int depth) {
        if (item == null || item.isEmpty()) return;
        totals.merge(material(item.getType()), item.getAmount(), Integer::sum);
        if (depth >= 2 || !item.hasItemMeta()) return;
        ItemMeta meta = item.getItemMeta();
        if (meta instanceof BlockStateMeta bsm && bsm.getBlockState() instanceof Container container) {
            for (ItemStack nested : container.getInventory().getContents())
                addStack(totals, nested, depth + 1);
        } else if (meta instanceof BundleMeta bundle) {
            for (ItemStack nested : bundle.getItems())
                addStack(totals, nested, depth + 1);
        }
    }

    private static Map<String, Integer> totals(ItemStack[] stacks) {
        Map<String, Integer> totals = new TreeMap<>();
        for (ItemStack item : stacks) addStack(totals, item, 0);
        return totals;
    }

    static List<String> resolveFilter(String filter) {
        return switch (filter) {
            case "iron", "gold", "netherite" -> List.of(filter + "_ingot");
            case "totem" -> List.of("totem_of_undying");
            case "rocket" -> List.of("firework_rocket");
            case "chicken" -> List.of("chicken", "cooked_chicken");
            case "beef", "steak" -> List.of("beef", "cooked_beef");
            case "pork", "porkchop" -> List.of("porkchop", "cooked_porkchop");
            case "mutton" -> List.of("mutton", "cooked_mutton");
            case "rabbit" -> List.of("rabbit", "cooked_rabbit");
            case "cod" -> List.of("cod", "cooked_cod");
            case "salmon" -> List.of("salmon", "cooked_salmon");
            case "fish" -> List.of("cod", "cooked_cod", "salmon", "cooked_salmon");
            case "potato" -> List.of("potato", "baked_potato");
            default -> List.of(filter);
        };
    }

    private static String items(ItemStack[] stacks, String filter, int maxLen) {
        Map<String, Integer> totals = totals(stacks);
        if (filter != null) {
            List<String> candidates = resolveFilter(filter);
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

    private static String readTail(Path path, int maxBytes) {
        if (!Files.isRegularFile(path)) return "";
        try (FileChannel ch = FileChannel.open(path, StandardOpenOption.READ)) {
            long size = ch.size();
            if (size <= 0) return "";
            int len = (int) Math.min(size, maxBytes);
            long pos = size - len;
            ch.position(pos);
            ByteBuffer buf = ByteBuffer.allocate(len);
            while (buf.hasRemaining() && ch.read(buf) > 0) {}
            String text = new String(buf.array(), 0, buf.position(), StandardCharsets.UTF_8);
            if (pos > 0) {
                int nl = text.indexOf('\n');
                if (nl >= 0 && nl + 1 < text.length()) text = text.substring(nl + 1);
            }
            return text;
        } catch (IOException e) {
            return "";
        }
    }

    private static final Pattern IPV4 = Pattern.compile("(?:\\d{1,3}\\.){3}\\d{1,3}(?::\\d+)?");
    private static final Pattern UUID_PAT = Pattern.compile("[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}");
    private static final Pattern URL_PAT = Pattern.compile("https?://\\S+", Pattern.CASE_INSENSITIVE);
    private static final Pattern SECRET_LINE = Pattern.compile(
        "(?i)(?:/login\\b|/l\\b|/register\\b|/reg\\b|/changepassword\\b|/cp\\b|/msg\\b|/tell\\b|/w\\b|/r\\b|password\\b|token\\b|secret\\b|bridge\\.key|vision\\.key|bearer\\s+[a-z0-9_.-]+|v1\\.[a-z0-9_]{1,16}\\.\\d{10}\\.[a-f0-9]{32}|api[_-]?key|authme\\b)");
    private static final Pattern DOMAIN_OR_PKG = Pattern.compile("(?<=[a-zA-Z0-9_-])\\.(?=[a-zA-Z])");
    private static final Pattern LONG_WORD = Pattern.compile("[\\w-]{36,}");

    static String sanitizeLogLine(String raw) {
        if (raw == null) return null;
        String trimmed = raw.strip();
        if (trimmed.isEmpty()) return null;
        if (trimmed.contains("[DiscordSRV] Chat:") || trimmed.contains("[Not Secure]")) return null;
        if (SECRET_LINE.matcher(trimmed).find()) return null;
        String s = IPV4.matcher(trimmed).replaceAll("ip_hidden");
        s = UUID_PAT.matcher(s).replaceAll("uuid_hidden");
        s = URL_PAT.matcher(s).replaceAll("url_hidden");
        s = DOMAIN_OR_PKG.matcher(s).replaceAll(" ");
        s = s.replace('[', '(').replace(']', ')');
        s = s.replaceAll("[^a-zA-Z0-9_ ,.:;()=+%/!-]", " ");
        s = LONG_WORD.matcher(s).replaceAll("id_hidden");
        s = s.replaceAll("\\s+", " ").trim();
        if (s.length() > 260) s = s.substring(0, 257) + "...";
        if (s.startsWith("!") || s.startsWith("/")) s = s.substring(1).trim();
        return s.isEmpty() ? null : s;
    }

    static String formatLogs(String header, String tail, String filter, int maxLen) {
        boolean errOnly = filter != null && (filter.equals("errors") || filter.equals("warn") || filter.equals("warnings"));
        List<String> lines = new ArrayList<>();
        for (String line : tail.split("\\R")) {
            if (errOnly && !line.contains("/WARN]") && !line.contains("/ERROR]") &&
                !line.toLowerCase(Locale.ROOT).contains("exception")) continue;
            String cleanLine = sanitizeLogLine(line);
            if (cleanLine != null) lines.add(cleanLine);
        }
        int limit = errOnly ? 8 : 7;
        int start = Math.max(0, lines.size() - limit);
        StringJoiner out = new StringJoiner("; ");
        out.add(sanitizeLogLine(header) != null ? sanitizeLogLine(header) : header);
        if (lines.isEmpty()) {
            out.add(errOnly ? "No warnings or errors in recent log tail" : "No recent non-chat console lines");
        } else {
            for (int i = start; i < lines.size(); i++) {
                String cand = lines.get(i);
                if (out.length() + cand.length() + 2 > maxLen) break;
                out.add(cand);
            }
        }
        String text = out.toString();
        return text.length() <= maxLen ? text : text.substring(0, maxLen);
    }

    @EventHandler public void quit(PlayerQuitEvent event) { sessions.remove(event.getPlayer().getUniqueId()); }

    private void grant(Player p) {
        if (visionKey.isEmpty() || origin.isEmpty()) { p.sendMessage("Vision is unavailable on this installation."); return; }
        try {
            String scope = p.getName() + "." + (System.currentTimeMillis()/1000+90) + "." + UUID.randomUUID().toString().replace("-","");
            var mac = javax.crypto.Mac.getInstance("HmacSHA256");
            mac.init(new javax.crypto.spec.SecretKeySpec(visionKey.getBytes(StandardCharsets.US_ASCII),"HmacSHA256"));
            String token = "v1." + scope + "." + HexFormat.of().formatHex(mac.doFinal(scope.getBytes(StandardCharsets.US_ASCII)));
            p.sendPluginMessage(this,"xyran:vision_key",(origin + " " + token).getBytes(StandardCharsets.US_ASCII));
            p.sendMessage("Vision offer sent to Xyran Sharing (valid 90s for one question).");
        } catch (java.security.GeneralSecurityException error) { p.sendMessage("Vision authorization unavailable."); }
    }
    @EventHandler public void onJoin(PlayerJoinEvent event) {
        event.getPlayer().sendMessage("Xyran AI Sharing: /xyran vision prepares one optional game screenshot.");
    }
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void broken(BlockBreakEvent e) { session(e.getPlayer()).activity.record(now() / 1000, 0, material(e.getBlock().getType())); }
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void placed(BlockPlaceEvent e) { session(e.getPlayer()).activity.record(now() / 1000, 1, material(e.getBlockPlaced().getType())); }
    @EventHandler(priority = EventPriority.MONITOR, ignoreCancelled = true)
    public void hit(EntityDamageByEntityEvent e) {
        if (e.getDamager() instanceof Player p && e.getFinalDamage() > 0) session(p).activity.record(now() / 1000, 2, null);
    }
}
