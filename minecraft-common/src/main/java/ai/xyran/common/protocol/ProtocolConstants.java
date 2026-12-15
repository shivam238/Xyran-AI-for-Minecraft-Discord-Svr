package ai.xyran.common.protocol;

import java.util.regex.Pattern;

/**
 * Version-independent wire constants for Xyran AI — Minecraft Community Edition.
 */
public final class ProtocolConstants {
    public static final int XYRAN_PROTOCOL_VERSION = 1;
    public static final String VISION_CHANNEL_NAMESPACE = "xyran";
    public static final String VISION_CHANNEL_PATH = "vision_key";
    public static final String VISION_CHANNEL = "xyran:vision_key";
    public static final String CAPABILITY_CHANNEL_PATH = "capabilities";
    public static final String CAPABILITY_CHANNEL = "xyran:capabilities";

    public static final int MAX_JPEG_BYTES = 160_000;
    public static final int MAX_PLUGIN_PAYLOAD_BYTES = 512;
    public static final int MAX_BLOCK_STATE_LEN = 384;
    public static final long OFFER_TTL_SECONDS = 90L;
    public static final long CAPTURE_COOLDOWN_MS = 2_000L;

    public static final Pattern ALLOWED_ORIGIN = Pattern.compile(
        "https://xyran-[a-z0-9-]{2,48}[.][a-z0-9-]+[.]workers[.]dev"
    );
    public static final Pattern VISION_TOKEN = Pattern.compile(
        "v1[.][A-Za-z0-9_]{1,16}[.][0-9]{10}[.][a-f0-9]{32}[.][a-f0-9]{64}"
    );
    public static final Pattern SAFE_STATE = Pattern.compile(
        "[a-zA-Z0-9_:=, .\\[\\]{}-]{1,384}"
    );

    private ProtocolConstants() {}
}
