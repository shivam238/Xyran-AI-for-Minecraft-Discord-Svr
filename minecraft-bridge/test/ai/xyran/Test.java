package ai.xyran;
import java.util.*;

public class Test {
    public static void main(String[] args) {
        var a = new Activity();
        a.record(1000, 0, "stone"); a.record(1001, 1, "oak_planks"); a.record(1010, 2, null);
        assert a.report(1011).contains("1 broken (last: stone), 1 placed (last: oak_planks), 1 hits");
        assert !a.report(1120).contains("stone");
        assert a.report(1130).contains("0 hits");
        for (int k = 0; k < 10000; k++) a.record(1130, 0, "sand");
        assert a.report(1131).contains("10000 broken");
        var b = new Survey();
        Set<String> positions = new HashSet<>();
        while (b.cursor < Survey.VOLUME) {
            assert Math.max(Math.abs(b.dx()), Math.max(Math.abs(b.dy()), Math.abs(b.dz()))) <= 5;
            positions.add(b.dx() + ":" + b.dy() + ":" + b.dz());
            b.add(b.dy() == 0 ? "stone" : b.dy() < 0 ? null : "");
        }
        assert positions.size() == 1331 && b.solid == 121 && b.skipped == 605;
        assert Arrays.stream(b.heights).allMatch(h -> h == 6);
        assert b.report().contains("stone x121");
        assert b.report().contains("11x1x11");
        var hidden = new Survey();
        hidden.add("diamond_ore"); hidden.add("chest");
        assert !hidden.report().contains("diamond") && !hidden.report().contains("chest");
        var id = UUID.randomUUID().toString();
        assert new Link.Job(id, "stats", "Alex", null).valid();
        assert new Link.Job(id, "block", "Alex", null).valid();
        assert new Link.Job(id, "coords", "Alex", null).valid();
        assert new Link.Job(id, "chest", "Alex", null).valid();
        assert new Link.Job(id, "snapshot", "", null).valid();
        assert new Link.Job(id, "snapshot", "Alex", null).valid();
        for (String bad : List.of("command", "warp", "op", "console", "shutdown"))
            assert !new Link.Job(id, bad, "Alex", null).valid();
        assert !new Link.Job(id, "items", "Alex", "../foo").valid();
        assert !new Link.Job(id, "stats", "Alex;op", null).valid();
        assert Bridge.resolveFilter("chicken").equals(List.of("chicken", "cooked_chicken"));
        assert Bridge.resolveFilter("beef").equals(List.of("beef", "cooked_beef"));
        assert Bridge.resolveFilter("diamond").equals(List.of("diamond"));
        assert "riverleaf".equals(Bridge.matchUniquePrefix("river", List.of("riverleaf", "Steve")));
        assert Bridge.matchUniquePrefix("rive", List.of("riverleaf", "rivernight")) == null;
        assert Bridge.matchUniquePrefix("ri", List.of("riverleaf")) == null;
        assert new Link.Job(id, "logs", "", "errors").valid();
        assert new Link.Job(id, "logs", "riverleaf", null).valid();
        assert Bridge.sanitizeLogLine("[15:00:00] [Server thread/INFO]: riverleaf[/192.168.1.50:55555] logged in with uuid 12345678-1234-1234-1234-123456789abc")
            .equals("(15:00:00) (Server thread/INFO): riverleaf(/ip_hidden) logged in with uuid uuid_hidden");
        assert Bridge.sanitizeLogLine("[15:00:01] [Server thread/INFO]: player issued server command: /login mysecretpass") == null;
        assert Bridge.sanitizeLogLine("[15:00:02] [Server thread/INFO]: [DiscordSRV] Chat: hello") == null;
        String safeReport = Bridge.formatLogs(
            "TPS 20.0/20.0, MSPT 8.2ms, RAM 1024/4096MB, Online 1, Plugins 8",
            "[15:00:03] [Server thread/ERROR]: Could not pass java.lang.NullPointerException from XyranBridge.jar at https://evil.example.com\n" +
            "[15:00:04] [Server thread/INFO]: Player token=abcdef123456\n",
            "errors",
            1250);
        assert safeReport.length() <= 1250 : safeReport;
        assert safeReport.matches("^[a-zA-Z0-9_ ,.:;()=+%/!-]+$") : safeReport;
        assert !java.util.regex.Pattern.compile("^[!/]|[a-zA-Z0-9-]+\\.[a-zA-Z]{2,}").matcher(safeReport).find() : safeReport;
        assert !java.util.regex.Pattern.compile("[\\w-]{40,}").matcher(safeReport).find();
        assert safeReport.contains("java lang NullPointerException");
        Set<String> partial = new HashSet<>(List.of("stats", "gear"));
        assert Bridge.allowsTopic(partial, "stats");
        assert !Bridge.allowsTopic(partial, "coords");
        assert !Bridge.allowsTopic(partial, "snapshot");
        assert !Bridge.allowsTopic(partial, "unknown");
        Set<String> allTopics = new HashSet<>(List.of("online","stats","activity","gear","items","build","block","coords","chest"));
        assert Bridge.allowsTopic(allTopics, "snapshot");
        assert Bridge.sanitizeLogLine("Grant v1.Alex.1700000000.0123456789abcdef0123456789abcdef.deadbeef") == null;
        System.out.println("Java activity, survey and protocol assertions passed.");
    }
}
