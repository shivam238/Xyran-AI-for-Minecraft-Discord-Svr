package ai.xyran.client.common;

import ai.xyran.common.compatibility.XyranVersionInfo;
import ai.xyran.common.protocol.CapabilityMessage;
import ai.xyran.common.shared.HttpVisionClient;
import ai.xyran.common.shared.ImageEncoder;
import ai.xyran.common.shared.VisionConsentManager;
import java.awt.image.BufferedImage;
import java.util.List;
import java.util.Objects;

/**
 * Shared consent-based Vision controller across all Fabric Minecraft versions.
 */
public final class SharingClientCore {
    private static final System.Logger LOGGER = System.getLogger("XyranVision");

    private final ClientAdapter adapter;
    private final XyranVersionInfo versionInfo;
    private final VisionConsentManager consent = new VisionConsentManager();
    private final HttpVisionClient http = new HttpVisionClient();

    public SharingClientCore(ClientAdapter adapter, XyranVersionInfo versionInfo) {
        this.adapter = Objects.requireNonNull(adapter, "adapter");
        this.versionInfo = Objects.requireNonNull(versionInfo, "versionInfo");
    }

    public XyranVersionInfo versionInfo() {
        return versionInfo;
    }

    public CapabilityMessage buildCapabilities() {
        return new CapabilityMessage(
            versionInfo.component,
            versionInfo.xyranVersion,
            versionInfo.mcVersion,
            List.of("vision", "chat", "consent_v1")
        );
    }

    public void onVisionOfferReceived(String rawPayload) {
        String playerName = adapter.getPlayerName();
        Object conn = adapter.getConnectionToken();
        if (playerName == null || conn == null) return;
        String notice = consent.onOfferReceived(rawPayload, playerName, conn);
        if (notice != null) {
            adapter.sendSystemMessage(notice);
        }
    }

    public void onDisconnect() {
        consent.invalidate();
    }

    public boolean onAllowOutgoingChat(String message) {
        VisionConsentManager.ChatHandlingResult result = consent.onOutgoingChat(message, System.currentTimeMillis());
        if (result.notice != null) {
            adapter.sendSystemMessage(result.notice);
        }
        return result.allowSendToServer;
    }

    public void onOutgoingChatSent(String message) {
        String playerName = adapter.getPlayerName();
        Object conn = adapter.getConnectionToken();
        long now = System.currentTimeMillis();
        VisionConsentManager.ApprovedCapture cap = consent.claimForQuestion(message, conn, playerName, now);
        if (cap == null) return;

        adapter.executeOnRenderThread(() -> {
            if (consent.currentGeneration() != cap.revision
                || cap.grant.connection() != adapter.getConnectionToken()
                || !adapter.isInWorld()) {
                return;
            }
            String state = adapter.getTargetBlockState();
            adapter.captureMainRenderTarget((width, height, pixels, abgrInput, resource) -> {
                BufferedImage scaled;
                try (resource) {
                    scaled = ImageEncoder.scaleToRgb(width, height, pixels, abgrInput);
                } catch (Exception e) {
                    LOGGER.log(System.Logger.Level.WARNING, "[XyranVision] capture close " + e.getClass().getSimpleName());
                    return;
                }
                if (scaled == null) return;
                http.uploadBufferedFrame(
                    scaled,
                    playerName,
                    cap.grant,
                    cap.questionBody,
                    state,
                    cap.revision,
                    consent::currentGeneration,
                    () -> cap.grant.connection() == adapter.getConnectionToken(),
                    event -> {
                        LOGGER.log(System.Logger.Level.INFO, "[XyranVision] " + event);
                        System.out.println("[XyranVision] " + event);
                    }
                );
            });
        });
    }
}
