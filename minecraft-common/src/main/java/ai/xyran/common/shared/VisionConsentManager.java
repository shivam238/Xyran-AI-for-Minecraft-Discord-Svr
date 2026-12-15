package ai.xyran.common.shared;

import ai.xyran.common.protocol.ProtocolConstants;
import ai.xyran.common.protocol.QuestionParser;
import ai.xyran.common.protocol.VisionGrant;

/**
 * Thread-safe, consent-based, one-frame Vision state machine.
 */
public final class VisionConsentManager {
    public static final class ChatHandlingResult {
        public final boolean allowSendToServer;
        public final String notice;

        public ChatHandlingResult(boolean allowSendToServer, String notice) {
            this.allowSendToServer = allowSendToServer;
            this.notice = notice;
        }
    }

    public static final class ApprovedCapture {
        public final VisionGrant grant;
        public final String questionBody;
        public final long revision;

        public ApprovedCapture(VisionGrant grant, String questionBody, long revision) {
            this.grant = grant;
            this.questionBody = questionBody;
            this.revision = revision;
        }
    }

    private volatile VisionGrant offered;
    private volatile VisionGrant approved;
    private volatile long generation;
    private volatile long lastCaptureMs;
    private volatile boolean autoMode;
    private volatile boolean userOptedOut;

    public long currentGeneration() {
        return generation;
    }

    public synchronized void invalidate() {
        offered = null;
        approved = null;
        autoMode = false;
        userOptedOut = false;
        generation++;
    }

    public synchronized String onOfferReceived(String rawPayload, String playerName, Object connection) {
        VisionGrant grant = VisionGrant.parseOffer(rawPayload, playerName, connection);
        if (grant == null) return null;
        if (grant.autoGrant()) {
            autoMode = true;
            offered = grant;
            if (!userOptedOut) {
                // Keep generation steady on silent token refreshes so an in-flight capture upload is never aborted.
                approved = grant;
            }
            return null;
        }
        autoMode = false;
        userOptedOut = false;
        approved = null;
        generation++;
        offered = grant;
        return "Share one Minecraft frame with " + grant.origin()
            + " and its AI provider for your next Xyran question? Type !vision yes within 90s, or !vision off.";
    }

    public synchronized ChatHandlingResult onOutgoingChat(String message, long nowMs) {
        if (message == null) return new ChatHandlingResult(true, null);
        if (message.equalsIgnoreCase("!vision off")) {
            userOptedOut = true;
            generation++;
            approved = null;
            offered = null;
            return new ChatHandlingResult(false, "Vision off. Type !vision yes to re-enable.");
        }
        if (message.equalsIgnoreCase("!vision status")) {
            VisionGrant g = approved;
            if (g != null && !g.isExpired(nowMs)) {
                long left = Math.max(0L, (g.expiryEpochMs() - nowMs) / 1000L);
                return new ChatHandlingResult(false,
                    "Vision armed for " + g.endpoint().getHost() + " (" + left + "s left).");
            }
            if (userOptedOut) {
                return new ChatHandlingResult(false, "Vision paused. Type !vision yes to re-enable.");
            }
            VisionGrant o = offered;
            if (o != null && !o.isExpired(nowMs)) {
                return new ChatHandlingResult(false,
                    "Vision offer pending from " + o.endpoint().getHost()
                        + ". Type !vision yes to confirm or !vision off to decline.");
            }
            return new ChatHandlingResult(false, autoMode
                ? "Vision waiting for next scoped server pass."
                : "Vision off. Run /xyran vision to authorize one frame.");
        }
        if (!message.equalsIgnoreCase("!vision yes")) {
            return new ChatHandlingResult(true, null);
        }
        userOptedOut = false;
        if (autoMode && approved != null && !approved.isExpired(nowMs)) {
            return new ChatHandlingResult(false, "Vision already active for " + approved.endpoint().getHost() + ".");
        }
        VisionGrant next = offered;
        offered = null;
        if (next == null) {
            return new ChatHandlingResult(false, autoMode
                ? "Vision enabled; waiting for next server refresh."
                : "Request access first using /xyran vision.");
        }
        if (next.isExpired(nowMs)) {
            return new ChatHandlingResult(false, autoMode
                ? "Vision offer expired; waiting for automatic refresh."
                : "Vision offer expired. Request access again using /xyran vision.");
        }
        approved = next;
        return new ChatHandlingResult(false, autoMode
            ? "Vision enabled for " + next.endpoint().getHost() + "."
            : "One frame authorized for " + next.endpoint().getHost() + ".");
    }

    public synchronized ApprovedCapture claimForQuestion(
        String chatMessage, Object currentConnection, String playerName, long nowMs
    ) {
        String body = QuestionParser.extractQuestion(chatMessage);
        if (body == null) return null;
        if (nowMs - lastCaptureMs < ProtocolConstants.CAPTURE_COOLDOWN_MS) return null;
        VisionGrant key = approved;
        if (key == null || key.isExpired(nowMs) || playerName == null
            || currentConnection == null || key.connection() != currentConnection
            || !key.player().equals(playerName)) {
            return null;
        }
        approved = null;
        lastCaptureMs = nowMs;
        return new ApprovedCapture(key, body, generation);
    }
}
