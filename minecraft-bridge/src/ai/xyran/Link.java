package ai.xyran;

import com.google.gson.Gson;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.WebSocket;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.function.Consumer;

// Network callbacks only handle bounded protocol messages. No Bukkit objects
// are passed here. One worker transfers replies off the game tick thread.
final class Link implements AutoCloseable {
    private final URI endpoint;
    private static final Gson JSON = new Gson();
    record Job(String id, String kind, String name, String item) {
        boolean valid() {
            if (id == null || !id.matches("[a-f0-9-]{36}") || kind == null || name == null) return false;
            if (kind.equals("online")) return name.isEmpty() && item == null;
            if (kind.equals("logs"))
                return (name.isEmpty() || name.matches("[A-Za-z0-9_]{1,16}")) &&
                    (item == null || item.matches("[a-z0-9_]{1,32}"));
            if (kind.equals("snapshot")) return (name.isEmpty() || name.matches("[A-Za-z0-9_]{1,16}")) && item == null;
            return name.matches("[A-Za-z0-9_]{1,16}") &&
                (item == null || (kind.equals("items") && item.matches("[a-z0-9_]{1,48}"))) &&
                switch (kind) {
                    case "stats", "activity", "gear", "items", "build", "block", "coords", "chest" -> true;
                    default -> false;
                };
        }
    }
    private record Reply(String id, String text, Object data) {}
    private final ScheduledExecutorService io = Executors.newSingleThreadScheduledExecutor(
        Thread.ofPlatform().daemon().name("Xyran-IO").factory());
    private final String key;
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(10))
        .followRedirects(HttpClient.Redirect.NEVER).build();
    private final Consumer<Job> receive;
    private volatile WebSocket socket;
    private volatile boolean closed;
    private volatile long lastPong;
    private int failures;
    private final AtomicLong lastQuery = new AtomicLong();
    Link(URI endpoint, String key, Consumer<Job> receive) {
        this.endpoint = endpoint;
        this.key = key;
        this.receive = receive;
        io.execute(this::connect);
        io.scheduleWithFixedDelay(this::heartbeat, 20, 20, TimeUnit.SECONDS);
    }
    private void connect() {
        if (closed) return;
        try {
            var ws = client.newWebSocketBuilder().connectTimeout(Duration.ofSeconds(12))
                .header("Authorization", "Bearer " + key).buildAsync(endpoint, new Listener())
                .get(15, TimeUnit.SECONDS);
            if (closed) { ws.abort(); return; }
            lastPong = System.nanoTime();
            socket = ws;
            ws.request(1);
        } catch (Exception ignored) { retry(); }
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
        var ws = socket;
        if (ws == null) return;
        if (!online()) disconnect(ws);
        else send(ws, "ping");
    }
    boolean online() { return socket != null && System.nanoTime()-lastPong < 55_000_000_000L; }
    private void send(WebSocket ws, String text) {
        try {
            ws.sendText(text, true).orTimeout(5, TimeUnit.SECONDS)
                .exceptionally(err -> { disconnect(ws); return null; });
        } catch (RuntimeException e) { disconnect(ws); }
    }
    void reply(Job job, String text) {
        reply(job, text, null);
    }
    void reply(Job job, String text, Object data) {
        if (closed) return;
        io.execute(() -> {
            var ws = socket;
            if (ws != null) send(ws, JSON.toJson(new Reply(job.id(), text, data)));
        });
    }
    private final class Listener implements WebSocket.Listener {
        final StringBuilder data = new StringBuilder();
        @Override public void onOpen(WebSocket ws) { /* start demand after assignment */ }
        @Override public CompletionStage<?> onText(WebSocket ws, CharSequence part, boolean last) {
            if (ws != socket || closed) return null;
            if (data.length()+part.length() > 512) { disconnect(ws); return null; }
            data.append(part);
            if (last) {
                String payload = data.toString();
                data.setLength(0);
                if (payload.equals("pong")) {
                    lastPong = System.nanoTime();
                    io.execute(() -> failures = 0);
                } else {
                    long now = System.nanoTime();
                    if (now-lastQuery.get() >= 250_000_000L) {
                        lastQuery.set(now);
                        try {
                            Job job = JSON.fromJson(payload, Job.class);
                            if (job != null && job.valid()) receive.accept(job);
                        } catch (RuntimeException ignored) { /* discard invalid input */ }
                    }
                }
            }
            ws.request(1);
            return null;
        }
        @Override public CompletionStage<?> onClose(WebSocket ws,int code,String reason) {
            disconnect(ws); return null;
        }
        @Override public void onError(WebSocket ws,Throwable err) { disconnect(ws); }
    }
    @Override public void close() {
        closed = true;
        var ws = socket;
        if (ws != null) ws.abort();
        io.shutdownNow();
        client.shutdownNow();
    }
}
