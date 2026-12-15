package ai.xyran.common.protocol;

/**
 * Validated WebSocket job received from the Cloudflare Worker on {@code /paper/v1}.
 */
public final class LinkJob {
    public String id;
    public String kind;
    public String name;
    public String item;

    public LinkJob() {}

    public LinkJob(String id, String kind, String name, String item) {
        this.id = id;
        this.kind = kind;
        this.name = name;
        this.item = item;
    }

    public String id() { return id; }
    public String kind() { return kind; }
    public String name() { return name; }
    public String item() { return item; }

    public boolean valid() {
        if (id == null || !id.matches("[a-f0-9-]{36}") || kind == null || name == null) return false;
        if (kind.equals("online")) return name.isEmpty() && item == null;
        if (kind.equals("logs")) {
            return (name.isEmpty() || name.matches("[A-Za-z0-9_]{1,16}"))
                && (item == null || item.matches("[a-z0-9_]{1,32}"));
        }
        if (kind.equals("snapshot")) {
            return (name.isEmpty() || name.matches("[A-Za-z0-9_]{1,16}")) && item == null;
        }
        if (!name.matches("[A-Za-z0-9_]{1,16}")) return false;
        if (item != null && !(kind.equals("items") && item.matches("[a-z0-9_]{1,48}"))) return false;
        switch (kind) {
            case "stats":
            case "activity":
            case "gear":
            case "items":
            case "build":
            case "block":
            case "coords":
            case "chest":
                return true;
            default:
                return false;
        }
    }
}
