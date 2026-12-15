package ai.xyran.bridge.common;

import ai.xyran.common.protocol.CapabilityMessage;
import ai.xyran.common.protocol.LinkJob;
import ai.xyran.common.protocol.LogSanitizer;
import ai.xyran.common.protocol.ProtocolConstants;
import ai.xyran.common.protocol.QuestionParser;
import ai.xyran.common.protocol.VisionGrant;
import ai.xyran.common.shared.ActivityTracker;
import ai.xyran.common.shared.BuildSurvey;
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.StringJoiner;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;

/**
 * Shared server-side XyranBridge logic across all PaperMC versions.
 */
public final class BridgeCore {
    public static final List<String> TOPICS = List.of(
        "online", "stats", "activity", "gear", "items", "build", "block", "coords", "chest"
    );

    public static final class Session {
        public final ActivityTracker activity = new ActivityTracker();
        public final Set<String> sharing = new HashSet<>();
        public final Set<String> optedOut = new HashSet<>();
        public String sample;
        public long sampleAt;
        public CapabilityMessage clientCapabilities;
        public long lastAutoOfferAtMs;
    }

    private final ServerAdapter adapter;
    private final Map<UUID, Session> sessions = new HashMap<>();
    private final ExecutorService logIo;
    private final ScheduledExecutorService autoScheduler;
    private LinkClient link;
    private String origin = "";
    private volatile String visionKey = "";
    private volatile boolean defaultShareAll = false;
    private volatile boolean autoVision = false;
    private boolean scanning;
    private long nextScan;

    public BridgeCore(ServerAdapter adapter) {
        this.adapter = adapter;
        ThreadFactory factory = r -> {
            Thread t = new Thread(r, "Xyran-Log");
            t.setDaemon(true);
            return t;
        };
        this.logIo = Executors.newSingleThreadExecutor(factory);
        ThreadFactory autoFactory = r -> {
            Thread t = new Thread(r, "Xyran-AutoVision");
            t.setDaemon(true);
            return t;
        };
        this.autoScheduler = Executors.newSingleThreadScheduledExecutor(autoFactory);
    }

    public static long nowMs() {
        return System.nanoTime() / 1_000_000L;
    }

    public Session session(UUID playerId) {
        return sessions.computeIfAbsent(playerId, id -> new Session());
    }

    public static boolean allowsTopic(Set<String> sharing, String topic) {
        if (sharing == null || topic == null) return false;
        if (topic.equals("snapshot")) return sharing.containsAll(TOPICS);
        return TOPICS.contains(topic) && sharing.contains(topic);
    }

    public boolean defaultShareAll() {
        return defaultShareAll;
    }

    public void setDefaultShareAll(boolean value) {
        this.defaultShareAll = value;
    }

    public boolean shares(ServerAdapter.PlayerSummary p, String topic) {
        if (p == null || !p.visible || !p.hasUsePermission) return false;
        Session s = sessions.get(p.uuid);
        if (defaultShareAll) {
            if (s != null && s.optedOut.contains(topic)) return false;
            if ("snapshot".equals(topic)) {
                return s == null || s.optedOut.isEmpty();
            }
            return TOPICS.contains(topic);
        }
        return s != null && allowsTopic(s.sharing, topic);
    }

    public static String matchUniquePrefix(String query, Collection<String> onlineNames) {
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

    public ServerAdapter.PlayerSummary findVisiblePlayer(String name) {
        ServerAdapter.PlayerSummary exact = adapter.findExactPlayer(name);
        if (exact != null && exact.visible) return exact;
        List<ServerAdapter.PlayerSummary> visiblePlayers = new ArrayList<>();
        List<String> names = new ArrayList<>();
        for (ServerAdapter.PlayerSummary p : adapter.getOnlinePlayers()) {
            if (p.visible) {
                visiblePlayers.add(p);
                names.add(p.name);
            }
        }
        String resolved = matchUniquePrefix(name, names);
        if (resolved == null) return null;
        for (ServerAdapter.PlayerSummary p : visiblePlayers) {
            if (p.name.equals(resolved)) return p;
        }
        return null;
    }

    public void start(Path dataFolder) {
        try {
            String vk = Files.readString(dataFolder.resolve("vision.key")).strip();
            if (vk.matches("[0-9a-f]{64}")) visionKey = vk;
        } catch (IOException ignored) {}
        String key = "";
        try {
            key = Files.readString(dataFolder.resolve("bridge.key")).strip();
        } catch (IOException ignored) {}
        try {
            String candidate = Files.readString(dataFolder.resolve("origin")).strip();
            if (VisionGrant.isValidOrigin(candidate)) origin = candidate;
        } catch (IOException ignored) {}
        defaultShareAll = Files.isRegularFile(dataFolder.resolve("share_default_all"));
        autoVision = Files.isRegularFile(dataFolder.resolve("auto_vision"));
        if (autoVision && !origin.isEmpty() && !visionKey.isEmpty()) {
            autoScheduler.scheduleAtFixedRate(
                () -> adapter.runOnMainThread(this::refreshStaleAutoVision),
                45L,
                45L,
                TimeUnit.SECONDS
            );
        }

        if (!origin.isEmpty() && key.matches("[0-9a-f]{64}")) {
            link = new LinkClient(URI.create("wss" + origin.substring(5) + "/paper/v1"), key, job -> {
                long received = nowMs();
                adapter.runOnMainThread(() -> {
                    if (link != null && nowMs() - received < 2500L) {
                        handleJob(job);
                    }
                });
            });
        } else {
            adapter.logWarning("Local mode only. Missing or invalid bridge.key.");
        }
    }

    public void stop() {
        if (link != null) link.close();
        link = null;
        logIo.shutdownNow();
        autoScheduler.shutdownNow();
        sessions.clear();
    }

    public boolean isOnline() {
        return link != null && link.online();
    }

    public void onCommand(ServerAdapter.PlayerSummary p, String[] args) {
        if (p == null || (!p.op && !p.hasUsePermission)) return;
        if (args.length == 1 && args[0].equalsIgnoreCase("vision")) {
            grantVision(p);
            return;
        }
        if (args.length == 1 && args[0].equalsIgnoreCase("status")) {
            Set<String> active = session(p.uuid).sharing;
            adapter.sendPlainMessage(p.uuid, "Xyran AI cloud link: " + (isOnline() ? "connected" : "offline"));
            adapter.sendPlainMessage(p.uuid, "Vision: " + (!visionKey.isEmpty() && !origin.isEmpty() ? "configured (/xyran vision)" : "unavailable"));
            Session s = session(p.uuid);
            if (s.clientCapabilities != null) {
                adapter.sendPlainMessage(p.uuid, "Client mod: XyranSharing " + s.clientCapabilities.xyranVersion
                    + " (MC " + s.clientCapabilities.mcVersion + ", protocol " + s.clientCapabilities.protocol + ")");
            }
            adapter.sendPlainMessage(p.uuid, "Shared topics (" + active.size() + "/" + TOPICS.size() + "): "
                + (active.isEmpty() ? "none" : String.join(", ", active)));
            return;
        }
        sharingMenu(p, args);
        adapter.sendPlainMessage(p.uuid, "For one Vision question, type /xyran vision.");
        adapter.sendPlainMessage(p.uuid, "Xyran cloud link: " + (isOnline() ? "connected" : "offline"));
    }

    private void sharingMenu(ServerAdapter.PlayerSummary p, String[] args) {
        Session sess = session(p.uuid);
        Set<String> selected = sess.sharing;
        if (args.length == 2 && args[0].equalsIgnoreCase("share")) {
            String topic = args[1].toLowerCase(Locale.ROOT);
            if (defaultShareAll) {
                if (topic.equals("off")) sess.optedOut.addAll(TOPICS);
                else if (TOPICS.contains(topic) && !sess.optedOut.remove(topic)) sess.optedOut.add(topic);
            } else {
                if (topic.equals("off")) selected.clear();
                else if (TOPICS.contains(topic) && !selected.remove(topic)) selected.add(topic);
            }
        }
        adapter.sendPlainMessage(p.uuid, "Xyran sharing · click a topic to allow public replies until logout:");
        for (String topic : TOPICS) {
            adapter.sendClickableCommandMessage(
                p.uuid,
                topic + " " + ((defaultShareAll ? !sess.optedOut.contains(topic) : selected.contains(topic)) ? "ON" : "OFF"),
                "/xyran share " + topic
            );
        }
        adapter.sendClickableCommandMessage(p.uuid, "Turn all off", "/xyran share off");
    }

    public void grantVision(ServerAdapter.PlayerSummary p) {
        if (visionKey.isEmpty() || origin.isEmpty()) {
            adapter.sendPlainMessage(p.uuid, "Vision is unavailable on this installation.");
            return;
        }
        try {
            String payload = VisionGrant.createOfferPayload(
                origin, p.name, visionKey, System.currentTimeMillis() / 1000L
            );
            boolean sent = adapter.sendPluginMessage(
                p.uuid, ProtocolConstants.VISION_CHANNEL, payload.getBytes(StandardCharsets.US_ASCII)
            );
            if (sent) {
                adapter.sendPlainMessage(p.uuid, "Vision offer sent to Xyran Sharing (valid 90s for one question).");
            } else {
                adapter.sendPlainMessage(
                    p.uuid,
                    "Xyran Sharing is not listening on " + ProtocolConstants.VISION_CHANNEL
                        + ". Install XyranSharing matching your Minecraft version to use Vision; normal AI chat still works."
                );
            }
        } catch (GeneralSecurityException | IllegalArgumentException error) {
            adapter.sendPlainMessage(p.uuid, "Vision authorization unavailable.");
        }
    }

    public void onPlayerJoin(UUID playerId) {
        if (autoVision && !visionKey.isEmpty() && !origin.isEmpty()) {
            adapter.sendPlainMessage(playerId, "Xyran AI: auto-vision enabled (!vision off to pause).");
            autoScheduler.schedule(
                () -> adapter.runOnMainThread(() -> sendAutoVisionById(playerId)),
                1500L,
                TimeUnit.MILLISECONDS
            );
        } else {
            adapter.sendPlainMessage(playerId, "Xyran AI Sharing: /xyran vision prepares one optional game screenshot.");
        }
    }

    public void onVisionChannelRegistered(ServerAdapter.PlayerSummary p) {
        if (autoVision) {
            sendAutoVisionGrant(p);
        }
    }

    public void onPlayerChatQuestion(UUID playerId, String messageText) {
        if (!autoVision || visionKey.isEmpty() || origin.isEmpty()) return;
        if (QuestionParser.extractQuestion(messageText) == null) return;
        autoScheduler.schedule(
            () -> adapter.runOnMainThread(() -> sendAutoVisionById(playerId)),
            ProtocolConstants.CAPTURE_COOLDOWN_MS + 200L,
            TimeUnit.MILLISECONDS
        );
    }

    private void refreshStaleAutoVision() {
        if (!autoVision || visionKey.isEmpty() || origin.isEmpty()) return;
        long now = nowMs();
        for (ServerAdapter.PlayerSummary p : adapter.getOnlinePlayers()) {
            if (!p.visible || !p.hasUsePermission) continue;
            Session s = session(p.uuid);
            if (now - s.lastAutoOfferAtMs >= 45_000L) {
                sendAutoVisionGrant(p);
            }
        }
    }

    private void sendAutoVisionById(UUID playerId) {
        for (ServerAdapter.PlayerSummary p : adapter.getOnlinePlayers()) {
            if (p.uuid.equals(playerId)) {
                sendAutoVisionGrant(p);
                return;
            }
        }
    }

    private void sendAutoVisionGrant(ServerAdapter.PlayerSummary p) {
        if (!autoVision || visionKey.isEmpty() || origin.isEmpty() || p == null || !p.visible || !p.hasUsePermission) {
            return;
        }
        try {
            String payload = VisionGrant.createAutoOfferPayload(
                origin, p.name, visionKey, System.currentTimeMillis() / 1000L
            );
            if (adapter.sendPluginMessage(p.uuid, ProtocolConstants.VISION_CHANNEL, payload.getBytes(StandardCharsets.US_ASCII))) {
                session(p.uuid).lastAutoOfferAtMs = nowMs();
            }
        } catch (GeneralSecurityException | IllegalArgumentException ignored) {}
    }

    public void onPlayerQuit(UUID playerId) {
        sessions.remove(playerId);
    }

    public void onClientCapabilities(UUID playerId, byte[] rawBytes) {
        if (rawBytes == null || rawBytes.length > ProtocolConstants.MAX_PLUGIN_PAYLOAD_BYTES) return;
        CapabilityMessage msg = CapabilityMessage.fromJson(new String(rawBytes, StandardCharsets.UTF_8).strip());
        if (msg != null) {
            session(playerId).clientCapabilities = msg;
        }
    }

    public void recordBlockBreak(UUID playerId, String materialName) {
        session(playerId).activity.record(nowMs() / 1000L, 0, materialName);
    }

    public void recordBlockPlace(UUID playerId, String materialName) {
        session(playerId).activity.record(nowMs() / 1000L, 1, materialName);
    }

    public void recordHit(UUID playerId) {
        session(playerId).activity.record(nowMs() / 1000L, 2, null);
    }

    public void handleJob(LinkJob j) {
        if (j.kind().equals("logs")) {
            if (!j.name().isEmpty()) {
                ServerAdapter.PlayerSummary caller = adapter.findExactPlayer(j.name());
                if (caller == null || !caller.visible || !caller.op) {
                    link.reply(j, "Server console aur logs sirf OP admin hi dekh sakta hai.", null);
                    return;
                }
            }
            double[] tps = adapter.getTps();
            double mspt = adapter.getAverageTickTimeMs();
            Runtime rt = Runtime.getRuntime();
            long usedMb = (rt.totalMemory() - rt.freeMemory()) / (1024L * 1024L);
            long maxMb = rt.maxMemory() / (1024L * 1024L);
            List<String> disabled = new ArrayList<>();
            List<String> plugins = adapter.getPluginNames(disabled);
            int onlineCount = 0;
            for (ServerAdapter.PlayerSummary op : adapter.getOnlinePlayers()) {
                if (op.visible) onlineCount++;
            }
            int viewDist = adapter.getMainWorldViewDistance();
            String diff = adapter.getMainWorldDifficulty();
            String worldInfo = diff.isEmpty() ? "" : String.format(Locale.ROOT, ", View %d, %s", viewDist, diff);
            String header = String.format(Locale.ROOT,
                "MC %s, TPS %.1f/%.1f, MSPT %.1f ms, RAM %d/%dMB, Online %d/%d%s, Plugins (%d): %s%s",
                adapter.getMinecraftVersion(),
                Math.min(20.0, tps[0]), Math.min(20.0, tps[1]), mspt, usedMb, maxMb,
                onlineCount, adapter.getMaxPlayers(), worldInfo,
                plugins.size(), String.join(", ", plugins),
                !disabled.isEmpty() ? " (disabled: " + String.join(", ", disabled) + ")" : ""
            );
            String filter = j.item();
            Path logPath = Path.of("logs", "latest.log");
            logIo.execute(() -> {
                String tail = LogSanitizer.readTail(logPath, 16384);
                String report = LogSanitizer.formatLogs(header, tail, filter, 1250);
                if (link != null) link.reply(j, report, null);
            });
            return;
        }

        if (adapter.isServerBusy()) {
            link.reply(j, "Server busy hai. Thodi der baad pooch.", null);
            return;
        }

        if (j.kind().equals("online")) {
            List<ServerAdapter.PlayerSummary> all = adapter.getOnlinePlayers();
            if (all.isEmpty()) {
                link.reply(j, "Abhi server pe koi online nahi hai.", null);
                return;
            }
            List<String> names = all.stream()
                .filter(p -> shares(p, "online"))
                .map(p -> p.name)
                .sorted()
                .limit(20)
                .toList();
            link.reply(
                j,
                names.isEmpty() ? "Abhi server pe koi online nahi hai." : "Online (" + names.size() + "): " + String.join(", ", names),
                null
            );
            return;
        }

        if (j.kind().equals("snapshot") && j.name().isEmpty()) {
            link.reply(j, adapter.buildServerSnapshot(), null);
            return;
        }

        ServerAdapter.PlayerSummary p = findVisiblePlayer(j.name());
        if (p == null || !shares(p, j.kind())) {
            link.reply(j, "Player unavailable or sharing disabled.", null);
            return;
        }

        Session s = session(p.uuid);
        if (j.kind().equals("build")) {
            if (s.sample != null && nowMs() - s.sampleAt < 60000L) {
                link.reply(j, p.name + ": Recent sample (" + (nowMs() - s.sampleAt) / 1000L + "s ago): " + s.sample, null);
                return;
            }
            if (!startAutoSurvey(p, s, j)) {
                link.reply(j, p.name + ": Survey cooldown pe hai, thodi der baad pooch.", null);
            }
            return;
        }

        if (j.kind().equals("snapshot")) {
            link.reply(j, adapter.buildPlayerSnapshot(p.uuid, s.activity.report(nowMs() / 1000L)), null);
            return;
        }

        String blockName = j.kind().equals("block") ? adapter.targetBlockName(p.uuid) : null;
        String signText = j.kind().equals("block") && blockName != null ? adapter.targetSignText(p.uuid) : null;
        String entityHit = j.kind().equals("block") ? adapter.targetEntityOnly(p.uuid) : null;

        Object data = null;
        if (j.kind().equals("stats")) data = adapter.buildStatsData(p.uuid);
        else if (j.kind().equals("gear")) data = adapter.buildGearData(p.uuid);
        else if (j.kind().equals("block") && entityHit == null && signText == null) {
            data = adapter.buildBlockData(p.uuid, blockName == null ? "" : blockName);
        }

        String value;
        switch (j.kind()) {
            case "stats":
                value = adapter.formatStatsText(p.uuid);
                break;
            case "gear":
                value = adapter.formatGearText(p.uuid);
                break;
            case "activity":
                value = s.activity.report(nowMs() / 1000L);
                break;
            case "items":
                value = adapter.formatItemsText(p.uuid, j.item(), 850);
                break;
            case "block":
                value = entityHit != null
                    ? entityHit
                    : (blockName == null
                        ? "Koi block 32 blocks ke andar target nahi hai."
                        : (signText != null
                            ? "Target: " + blockName + " | Sign: \"" + signText + "\""
                            : "Target: " + blockName));
                break;
            case "coords":
                value = adapter.formatCoordsText(p.uuid);
                break;
            case "chest":
                value = adapter.formatChestText(p.uuid);
                break;
            default:
                value = "Unknown query.";
                break;
        }
        link.reply(j, p.name + ": " + value, data);
    }

    private boolean startAutoSurvey(ServerAdapter.PlayerSummary p, Session s, LinkJob j) {
        if (!adapter.areSurveyChunksLoaded(p.uuid)) return false;
        if (scanning || (nextScan != 0 && nowMs() < nextScan)) return false;
        if (adapter.resolveSurveyOrigin(p.uuid) == null) return false;
        scanning = true;
        nextScan = nowMs() + 10000L;
        adapter.scheduleSurveyTask(
            p.uuid,
            () -> shares(p, "build") && !adapter.isServerBusy(),
            report -> {
                scanning = false;
                s.sample = report;
                s.sampleAt = nowMs();
                if (link != null) link.reply(j, p.name + ": " + s.sample, null);
            },
            message -> {
                scanning = false;
                if (link != null) link.reply(j, p.name + ": " + message, null);
            }
        );
        return true;
    }
}
