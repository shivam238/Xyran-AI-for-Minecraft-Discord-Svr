package ai.xyran.common.protocol;

import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Objects;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

/**
 * Scoped, one-player, short-lived Vision authorization grant.
 */
public final class VisionGrant {
    private final URI endpoint;
    private final String origin;
    private final String token;
    private final String player;
    private final Object connection;
    private final long expiryEpochMs;
    private final boolean autoGrant;

    public VisionGrant(URI endpoint, String origin, String token, String player, Object connection, long expiryEpochMs) {
        this(endpoint, origin, token, player, connection, expiryEpochMs, false);
    }

    public VisionGrant(
        URI endpoint, String origin, String token, String player, Object connection, long expiryEpochMs, boolean autoGrant
    ) {
        this.endpoint = Objects.requireNonNull(endpoint, "endpoint");
        this.origin = Objects.requireNonNull(origin, "origin");
        this.token = Objects.requireNonNull(token, "token");
        this.player = Objects.requireNonNull(player, "player");
        this.connection = connection;
        this.expiryEpochMs = expiryEpochMs;
        this.autoGrant = autoGrant;
    }

    public URI endpoint() { return endpoint; }
    public String origin() { return origin; }
    public String token() { return token; }
    public String player() { return player; }
    public Object connection() { return connection; }
    public long expiryEpochMs() { return expiryEpochMs; }
    public boolean autoGrant() { return autoGrant; }

    public boolean isExpired(long nowMs) {
        return expiryEpochMs < nowMs;
    }

    public static boolean isValidOrigin(String origin) {
        return origin != null && ProtocolConstants.ALLOWED_ORIGIN.matcher(origin).matches();
    }

    /**
     * Parse and validate a {@code xyran:vision_key} plugin message payload on the client.
     * Returns {@code null} if malformed, untrusted origin, or bound to another player.
     */
    public static VisionGrant parseOffer(String rawPayload, String expectedPlayer, Object connection) {
        if (rawPayload == null || expectedPlayer == null || expectedPlayer.isEmpty()) return null;
        String cleaned = rawPayload.strip();
        String[] fields = cleaned.split(" ", -1);
        if (fields.length != 2 && fields.length != 3) return null;
        boolean auto = false;
        if (fields.length == 3) {
            if (!"auto".equals(fields[2])) return null;
            auto = true;
        }
        String origin = fields[0];
        String token = fields[1];
        if (!isValidOrigin(origin)) return null;
        if (!ProtocolConstants.VISION_TOKEN.matcher(token).matches()) return null;
        String[] parts = token.split("[.]");
        if (parts.length != 5) return null;
        String tokenPlayer = parts[1];
        if (!tokenPlayer.equals(expectedPlayer)) return null;
        long expirySec;
        try {
            expirySec = Long.parseLong(parts[2]);
        } catch (NumberFormatException e) {
            return null;
        }
        return new VisionGrant(
            URI.create(origin + "/client/v1/vision"),
            origin,
            token,
            tokenPlayer,
            connection,
            expirySec * 1000L,
            auto
        );
    }

    /**
     * Create a signed auto-armed v1 Vision payload ({@code "<origin> <token> auto"}) on opt-out servers.
     */
    public static String createAutoOfferPayload(String origin, String playerName, String visionKeyHex, long nowEpochSec)
        throws GeneralSecurityException {
        return createOfferPayload(origin, playerName, visionKeyHex, nowEpochSec) + " auto";
    }

    /**
     * Create a signed v1 Vision offer payload ({@code "<origin> <token>"}) on the server.
     */
    public static String createOfferPayload(String origin, String playerName, String visionKeyHex, long nowEpochSec)
        throws GeneralSecurityException {
        if (!isValidOrigin(origin)) {
            throw new IllegalArgumentException("Invalid Worker origin");
        }
        if (playerName == null || !playerName.matches("[A-Za-z0-9_]{1,16}")) {
            throw new IllegalArgumentException("Invalid player name");
        }
        if (visionKeyHex == null || !visionKeyHex.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("Invalid vision key");
        }
        long expiry = nowEpochSec + ProtocolConstants.OFFER_TTL_SECONDS;
        String nonce = UUID.randomUUID().toString().replace("-", "");
        String scope = playerName + "." + expiry + "." + nonce;
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(visionKeyHex.getBytes(StandardCharsets.US_ASCII), "HmacSHA256"));
        String sig = toHex(mac.doFinal(scope.getBytes(StandardCharsets.US_ASCII)));
        return origin + " v1." + scope + "." + sig;
    }

    /**
     * Verify HMAC-SHA256 signature and TTL of a v1 token (for testing and diagnostics).
     */
    public static boolean verifyToken(String token, String visionKeyHex, long nowEpochSec) {
        if (token == null || !ProtocolConstants.VISION_TOKEN.matcher(token).matches()) return false;
        if (visionKeyHex == null || !visionKeyHex.matches("[0-9a-f]{64}")) return false;
        String[] parts = token.split("[.]");
        if (parts.length != 5) return false;
        long expiry;
        try {
            expiry = Long.parseLong(parts[2]);
        } catch (NumberFormatException e) {
            return false;
        }
        long ttl = expiry - nowEpochSec;
        if (ttl < 0 || ttl > 120) return false;
        String scope = parts[1] + "." + parts[2] + "." + parts[3];
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(visionKeyHex.getBytes(StandardCharsets.US_ASCII), "HmacSHA256"));
            byte[] expected = toHex(mac.doFinal(scope.getBytes(StandardCharsets.US_ASCII))).getBytes(StandardCharsets.US_ASCII);
            byte[] actual = parts[4].getBytes(StandardCharsets.US_ASCII);
            return MessageDigest.isEqual(expected, actual);
        } catch (GeneralSecurityException e) {
            return false;
        }
    }

    public static String toHex(byte[] bytes) {
        StringBuilder sb = new StringBuilder(bytes.length * 2);
        for (byte b : bytes) {
            int v = b & 0xFF;
            sb.append(Character.forDigit(v >>> 4, 16));
            sb.append(Character.forDigit(v & 0x0F, 16));
        }
        return sb.toString();
    }
}
