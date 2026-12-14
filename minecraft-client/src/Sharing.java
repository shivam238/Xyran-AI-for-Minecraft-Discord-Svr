package ai.xyran.client;

import com.mojang.blaze3d.platform.NativeImage;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Base64;
import java.util.HexFormat;
import java.security.MessageDigest;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.regex.Pattern;
import javax.imageio.IIOImage;
import javax.imageio.ImageIO;
import javax.imageio.ImageWriteParam;
import javax.imageio.ImageWriter;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.message.v1.ClientSendMessageEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;

public final class Sharing implements ClientModInitializer {
    private static final Set<String> CONTROL_ONLY =
        Set.of("vision status", "status", "help", "usage", "forget", "enable", "disable", "reset confirm");

    private final ExecutorService uploader = Executors.newSingleThreadExecutor(
        Thread.ofPlatform().daemon().name("Xyran-Vision").factory());
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(5))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
    private volatile long lastCaptureMs;
    private record Grant(URI endpoint, String token, Object connection, long expiry) {}
    private volatile Grant offered, approved;
    private volatile long generation;
    private static void notice(String text) {
        var player = Minecraft.getInstance().player;
        if (player != null) player.sendSystemMessage(net.minecraft.network.chat.Component.literal(text));
    }

    private record VisionKeyPayload(String key) implements CustomPacketPayload {
        static final Type<VisionKeyPayload> ID =
            new Type<>(Identifier.fromNamespaceAndPath("xyran", "vision_key"));
        static final StreamCodec<RegistryFriendlyByteBuf, VisionKeyPayload> CODEC =
            StreamCodec.of(
                (buf, payload) -> buf.writeBytes(payload.key().getBytes(StandardCharsets.US_ASCII)),
                buf -> {
                    byte[] bytes = new byte[Math.min(buf.readableBytes(), 512)];
                    buf.readBytes(bytes);
                    return new VisionKeyPayload(new String(bytes, StandardCharsets.US_ASCII).strip());
                }
            );
        @Override public Type<? extends CustomPacketPayload> type() { return ID; }
    }

    @Override
    public void onInitializeClient() {
        PayloadTypeRegistry.clientboundPlay().register(VisionKeyPayload.ID, VisionKeyPayload.CODEC);
        ClientPlayNetworking.registerGlobalReceiver(VisionKeyPayload.ID, (payload, context) -> {
            String[] fields = payload.key().split(" ", -1);
            if (fields.length != 2 || !fields[0].matches("https://xyran-[a-f0-9]{32}[.][a-z0-9-]+[.]workers[.]dev")
                || !fields[1].matches("v1[.][A-Za-z0-9_]{1,16}[.][0-9]{10}[.][a-f0-9]{32}[.][a-f0-9]{64}")) return;
            var mc = Minecraft.getInstance();
            if (mc.player == null || !fields[1].split("[.]")[1].equals(mc.player.getScoreboardName())) return;
            approved = null; generation++;
            offered = new Grant(URI.create(fields[0]+"/client/v1/vision"),fields[1], mc.getConnection(),
                Long.parseLong(fields[1].split("[.]")[2])*1000);
            notice("Share one Minecraft frame with "+fields[0]+" and its AI provider for your next Xyran question? Type !vision yes within 90s, or !vision off.");
        });
        net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents.DISCONNECT.register((handler,mc)->{
            approved = offered = null; generation++;
        });
        ClientSendMessageEvents.ALLOW_CHAT.register(message -> {
            if (message.equalsIgnoreCase("!vision off")) { generation++; approved = offered = null; notice("Vision off."); return false; }
            if (message.equalsIgnoreCase("!vision status")) {
                long now = System.currentTimeMillis();
                Grant g = approved;
                if (g != null && g.expiry >= now) {
                    notice("Vision armed for " + g.endpoint.getHost() + " (" + ((g.expiry - now) / 1000) + "s left).");
                } else if (offered != null && offered.expiry >= now) {
                    notice("Vision offer pending from " + offered.endpoint.getHost() + ". Type !vision yes to confirm or !vision off to decline.");
                } else {
                    notice("Vision off. Run /xyran vision to authorize one frame.");
                }
                return false;
            }
            if (!message.equalsIgnoreCase("!vision yes")) return true;
            Grant next = offered;
            offered = null;
            if (next == null) {
                notice("Request access first using /xyran vision.");
            } else if (next.expiry < System.currentTimeMillis()) {
                notice("Vision offer expired. Request access again using /xyran vision.");
            } else {
                approved = next;
                notice("One frame authorized for " + next.endpoint.getHost() + ".");
            }
            return false;
        });
        ClientSendMessageEvents.CHAT.register(message -> {
            String body = question(message);
            if (body == null) return;
            long now = System.currentTimeMillis();
            if (now - lastCaptureMs < 2000) return;
            var key = approved;
            Minecraft mc = Minecraft.getInstance();
            if (key == null || key.expiry < now || mc.player == null || key.connection != mc.getConnection()) return;
            approved = null;
            long revision = generation;
            lastCaptureMs = now;
            String player = mc.player.getScoreboardName();
            mc.execute(() -> {
                if (revision != generation || key.connection != mc.getConnection()) return;
                var target = mc.gameRenderer != null ? mc.gameRenderer.mainRenderTarget() : null;
                if (target == null || mc.level == null) return;
                String state = mc.hitResult instanceof BlockHitResult hit && hit.getType() == HitResult.Type.BLOCK
                    ? mc.level.getBlockState(hit.getBlockPos()).toString() : "";
                Screenshot.takeScreenshot(target, image -> uploadScreenshot(image, player, key, body, state, revision));
            });
        });
    }

    private static final Pattern XYRAN_WORD =
        Pattern.compile("(?i)(?:^|\\s)@?xyran(?=$|[\\s,?!.:])[,:]?");
    private static final Pattern AI_PREFIX =
        Pattern.compile("(?i)^@ai[:,]?\\s+(.+)$");
    private static final Pattern LINK_CMD =
        Pattern.compile("(?i)^(?:link(?:\\s+\\d{6})?|unlink)$");

    private static String question(String message) {
        if (message == null) return null;
        String trimmed = message.trim();
        String body;
        var aiMatch = AI_PREFIX.matcher(trimmed);
        if (aiMatch.matches()) {
            body = aiMatch.group(1).trim();
        } else {
            var m = XYRAN_WORD.matcher(trimmed);
            if (!m.find()) return null;
            body = m.replaceAll(" ").replaceAll("\\s+", " ").trim();
        }
        String lower = body.toLowerCase(Locale.ROOT);
        return body.isEmpty() || CONTROL_ONLY.contains(lower) || LINK_CMD.matcher(lower).matches() ? null : body;
    }

    private static void log(String event) {
        System.getLogger("XyranVision").log(System.Logger.Level.INFO, "[XyranVision] " + event);
    }

    private HttpRequest request(Grant key, String payload, int seconds) {
        return HttpRequest.newBuilder(key.endpoint)
            .timeout(Duration.ofSeconds(seconds))
            .header("Authorization", "Bearer " + key.token)
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(payload, StandardCharsets.UTF_8)).build();
    }

    private void uploadScreenshot(NativeImage image, String player, Grant key, String body, String state, long revision) {
        BufferedImage scaled;
        try (image) {
            int w = image.getWidth();
            int h = image.getHeight();
            if (w <= 0 || h <= 0) return;
            int targetW = Math.min(w, 800);
            int targetH = Math.max(1, (int) Math.round(h * (targetW / (double) w)));
            scaled = new BufferedImage(targetW, targetH, BufferedImage.TYPE_INT_RGB);
            for (int y = 0; y < targetH; y++) {
                int sy = Math.min(h - 1, (int) ((long) y * h / targetH));
                for (int x = 0; x < targetW; x++) {
                    int sx = Math.min(w - 1, (int) ((long) x * w / targetW));
                    scaled.setRGB(x, y, image.getPixel(sx, sy));
                }
            }
        }
        uploader.execute(() -> {
            try {
                byte[] jpeg = encodeJpeg(scaled, 0.78f);
                if (jpeg.length > 160_000) jpeg = encodeJpeg(scaled, 0.58f);
                if (jpeg.length == 0 || jpeg.length > 160_000) {
                    log("JPEG outside upload limit");
                    return;
                }
                String hash = HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(body.replaceAll("\\s+", " ").getBytes(StandardCharsets.UTF_8)));
                String fields = "{\"player\":\"" + player + "\",\"probe\":\"" + hash + "\"";
                byte[] frame = jpeg;
                if (generation != revision || System.currentTimeMillis() >= key.expiry) return;
                http.sendAsync(request(key, fields + "}", 22), HttpResponse.BodyHandlers.discarding())
                    .thenAcceptAsync(response -> {
                        if (response.statusCode() == 204) return;
                        if (response.statusCode() != 202) {
                            log("request HTTP " + response.statusCode());
                            return;
                        }
                        String safe = state.matches("[a-zA-Z0-9_:=, .\\[\\]{}-]{1,384}") ? state : "";
                        String payload = fields + ",\"state\":\"" + safe + "\",\"image\":\""
                            + Base64.getEncoder().encodeToString(frame) + "\"}";
                        try {
                            if (generation != revision || System.currentTimeMillis() >= key.expiry) return;
                            int status = http.send(request(key, payload, 6), HttpResponse.BodyHandlers.discarding()).statusCode();
                            log("upload HTTP " + status);
                        } catch (Exception error) {
                            log("upload " + error.getClass().getSimpleName());
                        }
                    }, uploader).exceptionally(error -> {
                        log("request " + (error.getCause() == null ? error : error.getCause()).getClass().getSimpleName());
                        return null;
                    });
            } catch (Exception error) {
                log("capture " + error.getClass().getSimpleName());
            }
        });
    }

    private static byte[] encodeJpeg(BufferedImage img, float quality) throws Exception {
        var out = new ByteArrayOutputStream(32768);
        var writers = ImageIO.getImageWritersByFormatName("jpg");
        if (!writers.hasNext()) return new byte[0];
        ImageWriter writer = writers.next();
        try (var ios = ImageIO.createImageOutputStream(out)) {
            writer.setOutput(ios);
            ImageWriteParam param = writer.getDefaultWriteParam();
            if (param.canWriteCompressed()) {
                param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
                param.setCompressionQuality(quality);
            }
            writer.write(null, new IIOImage(img, null, null), param);
        } finally {
            writer.dispose();
        }
        return out.toByteArray();
    }
}
