package ai.xyran.common.protocol;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Extracts and normalizes Xyran AI prompts and computes SHA-256 probe hashes
 * matching the Cloudflare Worker's {@code frameKey()} implementation.
 */
public final class QuestionParser {
    private static final Set<String> CONTROL_ONLY = Set.of(
        "vision status", "status", "help", "usage", "forget", "enable", "disable", "reset confirm"
    );
    private static final Pattern XYRAN_WORD =
        Pattern.compile("(?i)(?:^|\\s)@?xyran(?=$|[\\s,?!.:])[,:]?");
    private static final Pattern AI_PREFIX =
        Pattern.compile("(?i)^@ai[:,]?\\s+(.+)$");
    private static final Pattern LINK_CMD =
        Pattern.compile("(?i)^(?:link(?:\\s+\\d{6})?|unlink)$");

    private QuestionParser() {}

    public static String extractQuestion(String message) {
        if (message == null) return null;
        String trimmed = message.trim();
        if (trimmed.isEmpty()) return null;
        String body;
        Matcher aiMatch = AI_PREFIX.matcher(trimmed);
        if (aiMatch.matches()) {
            body = aiMatch.group(1).trim();
        } else {
            Matcher m = XYRAN_WORD.matcher(trimmed);
            if (!m.find()) return null;
            body = m.replaceAll(" ").replaceAll("\\s+", " ").trim();
        }
        String lower = body.toLowerCase(Locale.ROOT);
        if (body.isEmpty() || CONTROL_ONLY.contains(lower) || LINK_CMD.matcher(lower).matches()) {
            return null;
        }
        return body;
    }

    public static String normalizePrompt(String prompt) {
        if (prompt == null) return "";
        return prompt.trim().replaceAll("\\s+", " ");
    }

    public static String probeHash(String prompt) {
        String normalized = normalizePrompt(prompt);
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(normalized.getBytes(StandardCharsets.UTF_8));
            return VisionGrant.toHex(digest);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }

    public static String sanitizeBlockState(String rawState) {
        if (rawState == null || rawState.isEmpty()) return "";
        return ProtocolConstants.SAFE_STATE.matcher(rawState).matches() ? rawState : "";
    }
}
