package ai.xyran.bridge.common;

import ai.xyran.common.protocol.LinkJob;
import ai.xyran.common.protocol.LinkReply;
import com.google.gson.Gson;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import java.util.function.Consumer;

/**
 * Java 17 compatible WebSocket link client to the Cloudflare Worker ({@code /paper/v1}).
 */
public final class LinkClient implements AutoCloseable {
    private static final Gson JSON = new Gson();
    private final URI endpoint;
    private final ScheduledExecutorService io;
    private final ExecutorService httpPool;
    private final String key;
    private final HttpClient client;
    private final Consumer<LinkJob> receive;
    private volatile WebSocket socket;
    private volatile boolean closed;
    private volatile long lastPong;
    private int failures;
    private final AtomicLong lastQuery = new AtomicLong();

    public LinkClient(URI endpoint, String key, Consumer<LinkJob> receive) {
        this.endpoint = endpoint;
        this.key = key;
        this.receive = receive;
        ThreadFactory factory = r -> {
            Thread t = new Thread(r, "Xyran-IO");
            t.setDaemon(true);
            return t;
        };
        this.io = Executors.newSingleThreadScheduledExecutor(factory);
        this.httpPool = Executors.newCachedThreadPool(r -> {
            Thread t = new Thread(r, "Xyran-HTTP");
            t.setDaemon(true);
            return t;
        });
        this.client = HttpClient.newBuilder()
            .executor(httpPool)
            .connectTimeout(Duration.ofSeconds(10))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();
        this.io.execute(this::connect);
        this.io.scheduleWithFixedDelay(this::heartbeat, 20, 20, TimeUnit.SECONDS);
    }

    private void connect() {
        if (closed) return;
        try {
            WebSocket ws = client.newWebSocketBuilder()
                .connectTimeout(Duration.ofSeconds(12))
                .header("Authorization", "Bearer " + key)
                .buildAsync(endpoint, new Listener())
                .get(15, TimeUnit.SECONDS);
            if (closed) {
                ws.abort();
                return;
            }
            lastPong = System.nanoTime();
            socket = ws;
            ws.request(1);
        } catch (Exception ignored) {
            retry();
        }
    }

    private void retry() {
        if (closed) return;
        int seconds = Math.min(120, 3 << Math.min(failures++, 6)) + ThreadLocalRandom.current().nextInt(4);
        io.schedule(this::connect, seconds, TimeUnit.SECONDS);
    }

    private void disconnect(WebSocket ws) {
        if (ws == null || closed) return;
        io.execute(() -> {
            if (socket != ws) return;
            socket = null;
            ws.abort();
            retry();
        });
    }

    private void heartbeat() {
        WebSocket ws = socket;
        if (ws == null) return;
        if (!online()) disconnect(ws);
        else send(ws, "ping");
    }

    public boolean online() {
        return socket != null && System.nanoTime() - lastPong < 55_000_000_000L;
    }

    private void send(WebSocket ws, String text) {
        try {
            ws.sendText(text, true)
                .orTimeout(5, TimeUnit.SECONDS)
                .exceptionally(err -> {
                    disconnect(ws);
                    return null;
                });
        } catch (RuntimeException e) {
            disconnect(ws);
        }
    }

    public void reply(LinkJob job, String text, Object data) {
        if (closed) return;
        io.execute(() -> {
            WebSocket ws = socket;
            if (ws != null) {
                send(ws, JSON.toJson(new LinkReply(job.id(), text, data)));
            }
        });
    }

    private final class Listener implements WebSocket.Listener {
        final StringBuilder data = new StringBuilder();

        @Override
        public void onOpen(WebSocket ws) {}

        @Override
        public CompletionStage<?> onText(WebSocket ws, CharSequence part, boolean last) {
            if (ws != socket || closed) return null;
            if (data.length() + part.length() > 512) {
                disconnect(ws);
                return null;
            }
            data.append(part);
            if (last) {
                String payload = data.toString();
                data.setLength(0);
                if (payload.equals("pong")) {
                    lastPong = System.nanoTime();
                    io.execute(() -> failures = 0);
                } else {
                    long now = System.nanoTime();
                    if (now - lastQuery.get() >= 250_000_000L) {
                        lastQuery.set(now);
                        try {
                            LinkJob job = JSON.fromJson(payload, LinkJob.class);
                            if (job != null && job.valid()) receive.accept(job);
                        } catch (RuntimeException ignored) {}
                    }
                }
            }
            ws.request(1);
            return null;
        }

        @Override
        public CompletionStage<?> onClose(WebSocket ws, int code, String reason) {
            disconnect(ws);
            return null;
        }

        @Override
        public void onError(WebSocket ws, Throwable err) {
            disconnect(ws);
        }
    }

    @Override
    public void close() {
        closed = true;
        WebSocket ws = socket;
        if (ws != null) ws.abort();
        io.shutdownNow();
        httpPool.shutdownNow();
        if (client instanceof AutoCloseable) {
            try {
                ((AutoCloseable) client).close();
            } catch (Exception ignored) {}
        }
    }
}
