package ai.xyran.common.protocol;

/**
 * Outbound WebSocket reply payload sent to the Cloudflare Worker on {@code /paper/v1}.
 */
public final class LinkReply {
    public final String id;
    public final String text;
    public final Object data;

    public LinkReply(String id, String text, Object data) {
        this.id = id;
        this.text = text;
        this.data = data;
    }
}
