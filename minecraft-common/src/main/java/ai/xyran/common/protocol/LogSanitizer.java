package ai.xyran.common.protocol;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.StringJoiner;
import java.util.regex.Pattern;

/**
 * Redacts IPs, UUIDs, URLs, credentials, and chat relay lines from server log tails.
 */
public final class LogSanitizer {
    private static final Pattern IPV4 = Pattern.compile("(?:\\d{1,3}\\.){3}\\d{1,3}(?::\\d+)?");
    private static final Pattern UUID_PAT = Pattern.compile("[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}");
    private static final Pattern URL_PAT = Pattern.compile("https?://\\S+", Pattern.CASE_INSENSITIVE);
    private static final Pattern SECRET_LINE = Pattern.compile(
        "(?i)(?:/login\\b|/l\\b|/register\\b|/reg\\b|/changepassword\\b|/cp\\b|/msg\\b|/tell\\b|/w\\b|/r\\b|password\\b|token\\b|secret\\b|bridge\\.key|vision\\.key|bearer\\s+[a-z0-9_.-]+|v1\\.[a-z0-9_]{1,16}\\.\\d{10}\\.[a-f0-9]{32}|api[_-]?key|authme\\b)"
    );
    private static final Pattern DOMAIN_OR_PKG = Pattern.compile("(?<=[a-zA-Z0-9_-])\\.(?=[a-zA-Z])");
    private static final Pattern LONG_WORD = Pattern.compile("[\\w-]{36,}");

    private LogSanitizer() {}

    public static String readTail(Path path, int maxBytes) {
        if (!Files.isRegularFile(path)) return "";
        try (FileChannel ch = FileChannel.open(path, StandardOpenOption.READ)) {
            long size = ch.size();
            if (size <= 0) return "";
            int len = (int) Math.min(size, maxBytes);
            long pos = size - len;
            ch.position(pos);
            ByteBuffer buf = ByteBuffer.allocate(len);
            while (buf.hasRemaining() && ch.read(buf) > 0) {}
            String text = new String(buf.array(), 0, buf.position(), StandardCharsets.UTF_8);
            if (pos > 0) {
                int nl = text.indexOf('\n');
                if (nl >= 0 && nl + 1 < text.length()) text = text.substring(nl + 1);
            }
            return text;
        } catch (IOException e) {
            return "";
        }
    }

    public static String sanitizeLogLine(String raw) {
        if (raw == null) return null;
        String trimmed = raw.strip();
        if (trimmed.isEmpty()) return null;
        if (trimmed.contains("[DiscordSRV] Chat:") || trimmed.contains("[Not Secure]")) return null;
        if (SECRET_LINE.matcher(trimmed).find()) return null;
        String s = IPV4.matcher(trimmed).replaceAll("ip_hidden");
        s = UUID_PAT.matcher(s).replaceAll("uuid_hidden");
        s = URL_PAT.matcher(s).replaceAll("url_hidden");
        s = DOMAIN_OR_PKG.matcher(s).replaceAll(" ");
        s = s.replace('[', '(').replace(']', ')');
        s = s.replaceAll("[^a-zA-Z0-9_ ,.:;()=+%/!-]", " ");
        s = LONG_WORD.matcher(s).replaceAll("id_hidden");
        s = s.replaceAll("\\s+", " ").trim();
        if (s.length() > 260) s = s.substring(0, 257) + "...";
        if (s.startsWith("!") || s.startsWith("/")) s = s.substring(1).trim();
        return s.isEmpty() ? null : s;
    }

    public static String formatLogs(String header, String tail, String filter, int maxLen) {
        boolean errOnly = filter != null && (filter.equals("errors") || filter.equals("warn") || filter.equals("warnings"));
        List<String> lines = new ArrayList<>();
        for (String line : tail.split("\\R")) {
            if (errOnly && !line.contains("/WARN]") && !line.contains("/ERROR]")
                && !line.toLowerCase(Locale.ROOT).contains("exception")) {
                continue;
            }
            String cleanLine = sanitizeLogLine(line);
            if (cleanLine != null) lines.add(cleanLine);
        }
        int limit = errOnly ? 8 : 7;
        int start = Math.max(0, lines.size() - limit);
        StringJoiner out = new StringJoiner("; ");
        String safeHeader = sanitizeLogLine(header);
        out.add(safeHeader != null ? safeHeader : header);
        if (lines.isEmpty()) {
            out.add(errOnly ? "No warnings or errors in recent log tail" : "No recent non-chat console lines");
        } else {
            for (int i = start; i < lines.size(); i++) {
                String cand = lines.get(i);
                if (out.length() + cand.length() + 2 > maxLen) break;
                out.add(cand);
            }
        }
        String text = out.toString();
        return text.length() <= maxLen ? text : text.substring(0, maxLen);
    }
}
