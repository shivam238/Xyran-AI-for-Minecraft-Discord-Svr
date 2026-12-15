package ai.xyran;

import ai.xyran.bridge.common.LinkClient;
import ai.xyran.common.protocol.LinkJob;
import java.net.URI;
import java.util.function.Consumer;

/**
 * Compatibility wrapper preserving {@code ai.xyran.Link} for tests and callers.
 */
final class Link implements AutoCloseable {
    static final class Job {
        final LinkJob inner;

        Job(LinkJob inner) {
            this.inner = inner;
        }

        Job(String id, String kind, String name, String item) {
            this(new LinkJob(id, kind, name, item));
        }

        String id() { return inner.id(); }
        String kind() { return inner.kind(); }
        String name() { return inner.name(); }
        String item() { return inner.item(); }
        boolean valid() { return inner.valid(); }
    }

    private final LinkClient client;

    Link(URI endpoint, String key, Consumer<Job> receive) {
        this.client = new LinkClient(endpoint, key, lj -> receive.accept(new Job(lj)));
    }

    boolean online() {
        return client.online();
    }

    void reply(Job job, String text) {
        reply(job, text, null);
    }

    void reply(Job job, String text, Object data) {
        client.reply(job.inner, text, data);
    }

    @Override
    public void close() {
        client.close();
    }
}
