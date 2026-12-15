package ai.xyran.common.shared;

import ai.xyran.common.protocol.QuestionParser;
import ai.xyran.common.protocol.VisionGrant;
import java.awt.image.BufferedImage;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import java.util.function.LongSupplier;

/**
 * Java 17 compatible asynchronous probe + JPEG screenshot uploader for {@code /client/v1/vision}.
 */
public final class HttpVisionClient implements AutoCloseable {
    private final ExecutorService uploader;
    private final HttpClient http;

    public HttpVisionClient() {
        ThreadFactory factory = runnable -> {
            Thread t = new Thread(runnable, "Xyran-Vision");
            t.setDaemon(true);
            return t;
        };
        this.uploader = Executors.newSingleThreadExecutor(factory);
        this.http = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
    }

    private static HttpRequest buildPost(VisionGrant key, String payload, int timeoutSeconds) {
        return HttpRequest.newBuilder(key.endpoint())
            .timeout(Duration.ofSeconds(timeoutSeconds))
            .header("Authorization", "Bearer " + key.token())
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(payload, StandardCharsets.UTF_8))
            .build();
    }

    public void uploadBufferedFrame(
        BufferedImage scaled,
        String player,
        VisionGrant key,
        String body,
        String rawState,
        long revision,
        LongSupplier generationSupplier,
        BooleanSupplier connectionValid,
        Consumer<String> logger
    ) {
        if (scaled == null) return;
        uploader.execute(() -> {
            try {
                byte[] jpeg = ImageEncoder.encodeBoundedJpeg(scaled);
                if (jpeg.length == 0) {
                    logger.accept("JPEG outside upload limit");
                    return;
                }
                if (generationSupplier.getAsLong() != revision
                    || System.currentTimeMillis() >= key.expiryEpochMs()
                    || !connectionValid.getAsBoolean()) {
                    return;
                }
                String hash = QuestionParser.probeHash(body);
                String fields = "{\"player\":\"" + player + "\",\"probe\":\"" + hash + "\"";
                http.sendAsync(buildPost(key, fields + "}", 25), HttpResponse.BodyHandlers.discarding())
                    .thenAcceptAsync(response -> {
                        if (response.statusCode() == 204) {
                            logger.accept("request HTTP 204 (not requested)");
                            return;
                        }
                        if (response.statusCode() != 202) {
                            logger.accept("request HTTP " + response.statusCode());
                            return;
                        }
                        String safeState = QuestionParser.sanitizeBlockState(rawState);
                        String payload = fields + ",\"state\":\"" + safeState + "\",\"image\":\""
                            + Base64.getEncoder().encodeToString(jpeg) + "\"}";
                        try {
                            if (generationSupplier.getAsLong() != revision
                                || System.currentTimeMillis() >= key.expiryEpochMs()
                                || !connectionValid.getAsBoolean()) {
                                logger.accept("upload skipped (expired or invalidated)");
                                return;
                            }
                            int status = http.send(buildPost(key, payload, 10), HttpResponse.BodyHandlers.discarding()).statusCode();
                            logger.accept("upload HTTP " + status);
                        } catch (Exception error) {
                            logger.accept("upload " + error.getClass().getSimpleName());
                        }
                    }, uploader)
                    .exceptionally(error -> {
                        Throwable cause = error.getCause() == null ? error : error.getCause();
                        logger.accept("request " + cause.getClass().getSimpleName());
                        return null;
                    });
            } catch (Exception error) {
                logger.accept("capture " + error.getClass().getSimpleName());
            }
        });
    }

    @Override
    public void close() {
        uploader.shutdownNow();
    }
}
