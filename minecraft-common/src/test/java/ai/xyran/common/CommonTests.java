package ai.xyran.common;

import ai.xyran.common.protocol.*;
import ai.xyran.common.shared.*;
import java.awt.image.BufferedImage;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;

public final class CommonTests {
    public static void main(String[] args) throws Exception {
        testActivityAndSurvey();
        testLinkJobsAndSanitizer();
        testQuestionParserAndProbes();
        testVisionGrantAndConsentFlow();
        testImageEncoderAndColors();
        testCapabilities();
        System.out.println("minecraft-common Java 17 protocol & shared-utils tests passed.");
    }

    private static void testActivityAndSurvey() {
        var a = new ActivityTracker();
        a.record(1000, 0, "stone");
        a.record(1001, 1, "oak_planks");
        a.record(1010, 2, null);
        assert a.report(1011).contains("1 broken (last: stone), 1 placed (last: oak_planks), 1 hits");
        assert !a.report(1120).contains("stone");
        assert a.report(1130).contains("0 hits");
        for (int k = 0; k < 10000; k++) a.record(1130, 0, "sand");
        assert a.report(1131).contains("10000 broken");

        var b = new BuildSurvey();
        Set<String> positions = new HashSet<>();
        while (b.cursor < BuildSurvey.VOLUME) {
            assert Math.max(Math.abs(b.dx()), Math.max(Math.abs(b.dy()), Math.abs(b.dz()))) <= 5;
            positions.add(b.dx() + ":" + b.dy() + ":" + b.dz());
            b.add(b.dy() == 0 ? "stone" : b.dy() < 0 ? null : "");
        }
        assert positions.size() == 1331 && b.solid == 121 && b.skipped == 605;
        assert Arrays.stream(b.heights).allMatch(h -> h == 6);
        assert b.report().contains("stone x121");
        assert b.report().contains("11x1x11");

        var hidden = new BuildSurvey();
        hidden.add("diamond_ore");
        hidden.add("chest");
        assert !hidden.report().contains("diamond") && !hidden.report().contains("chest");
    }

    private static void testLinkJobsAndSanitizer() {
        String id = UUID.randomUUID().toString();
        assert new LinkJob(id, "stats", "Alex", null).valid();
        assert new LinkJob(id, "block", "Alex", null).valid();
        assert new LinkJob(id, "coords", "Alex", null).valid();
        assert new LinkJob(id, "chest", "Alex", null).valid();
        assert new LinkJob(id, "snapshot", "", null).valid();
        assert new LinkJob(id, "snapshot", "Alex", null).valid();
        for (String bad : List.of("command", "warp", "op", "console", "shutdown")) {
            assert !new LinkJob(id, bad, "Alex", null).valid();
        }
        assert !new LinkJob(id, "items", "Alex", "../foo").valid();
        assert !new LinkJob(id, "stats", "Alex;op", null).valid();
        assert ItemFilter.resolveFilter("chicken").equals(List.of("chicken", "cooked_chicken"));
        assert ItemFilter.resolveFilter("beef").equals(List.of("beef", "cooked_beef"));
        assert ItemFilter.resolveFilter("diamond").equals(List.of("diamond"));
        assert new LinkJob(id, "logs", "", "errors").valid();
        assert new LinkJob(id, "logs", "riverleaf", null).valid();
        assert LogSanitizer.sanitizeLogLine("[15:00:00] [Server thread/INFO]: riverleaf[/192.168.1.50:55555] logged in with uuid 12345678-1234-1234-1234-123456789abc")
            .equals("(15:00:00) (Server thread/INFO): riverleaf(/ip_hidden) logged in with uuid uuid_hidden");
        assert LogSanitizer.sanitizeLogLine("[15:00:01] [Server thread/INFO]: player issued server command: /login mysecretpass") == null;
        assert LogSanitizer.sanitizeLogLine("[15:00:02] [Server thread/INFO]: [DiscordSRV] Chat: hello") == null;
        assert LogSanitizer.sanitizeLogLine("Grant v1.Alex.1700000000.0123456789abcdef0123456789abcdef.deadbeef") == null;
    }

    private static void testQuestionParserAndProbes() throws Exception {
        assert "meri   screen pe kya dikh raha hai?".equals(QuestionParser.extractQuestion("@ai   meri   screen pe kya dikh raha hai?"));
        assert "मेरी स्क्रीन पर क्या दिख रहा है?".equals(QuestionParser.extractQuestion("xyran मेरी स्क्रीन पर क्या दिख रहा है?"));
        assert QuestionParser.extractQuestion("xyran status") == null;
        assert QuestionParser.extractQuestion("xyran link 123456") == null;
        assert QuestionParser.extractQuestion("hello world") == null;

        // Probe hash must match UTF-8 SHA-256 of whitespace-normalized prompt (including Hindi)
        String p1 = "  मेरी   स्क्रीन   पर क्या है? ";
        String p2 = "मेरी स्क्रीन पर क्या है?";
        assert QuestionParser.probeHash(p1).equals(QuestionParser.probeHash(p2));
        byte[] raw = MessageDigest.getInstance("SHA-256").digest(p2.getBytes(StandardCharsets.UTF_8));
        assert QuestionParser.probeHash(p1).equals(VisionGrant.toHex(raw));
    }

    private static void testVisionGrantAndConsentFlow() throws Exception {
        String origin = "https://xyran-" + "a".repeat(32) + ".example-sub.workers.dev";
        String secret = "f".repeat(64);
        long nowSec = System.currentTimeMillis() / 1000L;
        String payload = VisionGrant.createOfferPayload(origin, "Alex", secret, nowSec);
        String[] parts = payload.split(" ");
        assert VisionGrant.verifyToken(parts[1], secret, nowSec);
        assert !VisionGrant.verifyToken(parts[1], "e".repeat(64), nowSec);
        assert !VisionGrant.verifyToken(parts[1], secret, nowSec + 200);

        Object connA = new Object();
        Object connB = new Object();
        assert VisionGrant.parseOffer(payload, "Steve", connA) == null : "Wrong player must be rejected";
        assert VisionGrant.parseOffer("https://evil.example.com " + parts[1], "Alex", connA) == null : "Untrusted origin rejected";
        String namedOrigin = "https://xyran-smp-demo.example-sub.workers.dev";
        assert VisionGrant.isValidOrigin(namedOrigin) : "Valid named xyran worker origin accepted";
        assert !VisionGrant.isValidOrigin("http://xyran-smp-demo.example-sub.workers.dev") : "Non-HTTPS rejected";

        VisionConsentManager mgr = new VisionConsentManager();
        long t = nowSec * 1000L;
        // !vision yes without offer -> denied
        var noOffer = mgr.onOutgoingChat("!vision yes", t);
        assert !noOffer.allowSendToServer && noOffer.notice.contains("/xyran vision");

        // Receive offer -> status -> approve -> claim once -> rapid second question rejected
        String notice = mgr.onOfferReceived(payload, "Alex", connA);
        assert notice != null && notice.contains("!vision yes");
        assert mgr.onOutgoingChat("!vision status", t).notice.contains("pending");
        assert !mgr.onOutgoingChat("!vision yes", t).allowSendToServer;
        assert mgr.onOutgoingChat("!vision status", t).notice.contains("armed");

        // Wrong connection cannot claim
        assert mgr.claimForQuestion("@ai what is this?", connB, "Alex", t) == null;
        // Claim succeeds once
        var claimed = mgr.claimForQuestion("@ai मेरी स्क्रीन देखो", connA, "Alex", t);
        assert claimed != null && claimed.questionBody.equals("मेरी स्क्रीन देखो");
        // Rapid second question cannot reuse same grant
        assert mgr.claimForQuestion("@ai second question", connA, "Alex", t + 100) == null;
        assert mgr.claimForQuestion("@ai third question", connA, "Alex", t + 5000) == null;

        // Disconnect invalidates pending offer
        mgr.onOfferReceived(payload, "Alex", connA);
        mgr.invalidate();
        assert mgr.onOutgoingChat("!vision yes", t).notice.contains("/xyran vision");

        // Auto-scoped mode (Personal SMP opt-out): auto arms silently, prevents cross-player, respects !vision off & !vision yes
        String autoPayload1 = VisionGrant.createAutoOfferPayload(origin, "Alex", secret, nowSec);
        String autoPayload2 = VisionGrant.createAutoOfferPayload(origin, "Alex", secret, nowSec + 3);
        assert VisionGrant.parseOffer(autoPayload1, "Steve", connA) == null : "Auto offer must reject wrong player";
        assert VisionGrant.parseOffer(autoPayload1 + " bogus", "Alex", connA) == null : "Extra fields rejected";

        VisionConsentManager autoMgr = new VisionConsentManager();
        assert autoMgr.onOfferReceived(autoPayload1, "Alex", connA) == null : "Auto offer should arm silently";
        assert autoMgr.onOutgoingChat("!vision status", t).notice.contains("armed");
        var autoCap1 = autoMgr.claimForQuestion("@ai look here", connA, "Alex", t);
        assert autoCap1 != null && autoCap1.grant.autoGrant();
        // Rapid replay with same token blocked, then silent refresh re-arms automatically WITHOUT aborting in-flight capture revision!
        assert autoMgr.claimForQuestion("@ai fast again", connA, "Alex", t + 100) == null;
        assert autoMgr.onOfferReceived(autoPayload2, "Alex", connA) == null;
        assert autoMgr.currentGeneration() == autoCap1.revision : "Silent auto-refresh must not cancel in-flight upload!";
        var autoCap2 = autoMgr.claimForQuestion("@ai second check", connA, "Alex", t + 3000);
        assert autoCap2 != null && !autoCap2.grant.token().equals(autoCap1.grant.token());

        // !vision off pauses auto refreshes until player explicitly runs !vision yes
        assert !autoMgr.onOutgoingChat("!vision off", t + 4000).allowSendToServer;
        autoMgr.onOfferReceived(VisionGrant.createAutoOfferPayload(origin, "Alex", secret, nowSec + 5), "Alex", connA);
        assert autoMgr.claimForQuestion("@ai blocked while paused", connA, "Alex", t + 8000) == null;
        assert !autoMgr.onOutgoingChat("!vision yes", t + 8500).allowSendToServer;
        assert autoMgr.claimForQuestion("@ai resumed ok", connA, "Alex", t + 12000) != null;
    }

    private static void testImageEncoderAndColors() throws Exception {
        // Test ABGR (0xAABBGGRR) -> ARGB (0xAARRGGBB) conversion for legacy NativeImage.getPixelRGBA
        int pureRedAbgr = 0xFF0000FF;   // A=FF, B=00, G=00, R=FF
        int pureBlueAbgr = 0xFFFF0000;  // A=FF, B=FF, G=00, R=00
        assert ImageEncoder.abgrToArgb(pureRedAbgr) == 0xFFFF0000;
        assert ImageEncoder.abgrToArgb(pureBlueAbgr) == 0xFF0000FF;

        BufferedImage img = ImageEncoder.scaleToRgb(1600, 900, (x, y) -> pureRedAbgr, true);
        assert img != null && img.getWidth() == 800 && img.getHeight() == 450;
        assert (img.getRGB(0, 0) & 0x00FFFFFF) == 0xFF0000 : "Red channel must not swap with blue";

        byte[] jpeg = ImageEncoder.encodeBoundedJpeg(img);
        assert jpeg.length > 100 && jpeg.length <= ProtocolConstants.MAX_JPEG_BYTES;
    }

    private static void testCapabilities() {
        CapabilityMessage msg = new CapabilityMessage("sharing", "1.2.0", "26.1.2", List.of("vision", "chat"));
        String json = msg.toJson();
        CapabilityMessage parsed = CapabilityMessage.fromJson(json);
        assert parsed != null && parsed.protocol == 1 && "26.1.2".equals(parsed.mcVersion);
        assert CapabilityMessage.fromJson("not-json") == null;
    }
}
