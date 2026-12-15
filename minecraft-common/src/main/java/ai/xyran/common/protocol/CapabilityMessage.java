package ai.xyran.common.protocol;

import com.google.gson.Gson;
import java.util.List;

/**
 * Optional capability payload for {@code xyran:capabilities} diagnostics.
 * Never required for v1 Vision operation.
 */
public final class CapabilityMessage {
    private static final Gson GSON = new Gson();

    public int protocol = ProtocolConstants.XYRAN_PROTOCOL_VERSION;
    public String component;
    public String xyranVersion;
    public String mcVersion;
    public List<String> features;

    public CapabilityMessage() {}

    public CapabilityMessage(String component, String xyranVersion, String mcVersion, List<String> features) {
        this.protocol = ProtocolConstants.XYRAN_PROTOCOL_VERSION;
        this.component = component;
        this.xyranVersion = xyranVersion;
        this.mcVersion = mcVersion;
        this.features = features;
    }

    public String toJson() {
        return GSON.toJson(this);
    }

    public static CapabilityMessage fromJson(String json) {
        if (json == null || json.length() > ProtocolConstants.MAX_PLUGIN_PAYLOAD_BYTES) return null;
        try {
            CapabilityMessage msg = GSON.fromJson(json, CapabilityMessage.class);
            if (msg == null || msg.protocol <= 0 || msg.component == null) return null;
            return msg;
        } catch (RuntimeException ignored) {
            return null;
        }
    }
}
