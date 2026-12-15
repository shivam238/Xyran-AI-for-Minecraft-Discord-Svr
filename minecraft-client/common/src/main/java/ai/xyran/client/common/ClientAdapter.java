package ai.xyran.client.common;

import ai.xyran.common.shared.ImageEncoder;

/**
 * Version-specific Minecraft & Fabric adapter contract.
 */
public interface ClientAdapter {
    @FunctionalInterface
    interface FrameConsumer {
        void accept(int width, int height, ImageEncoder.IntPixelSource pixels, boolean abgrInput, AutoCloseable resource);
    }

    void sendSystemMessage(String text);

    String getPlayerName();

    Object getConnectionToken();

    boolean isInWorld();

    String getTargetBlockState();

    void executeOnRenderThread(Runnable task);

    void captureMainRenderTarget(FrameConsumer consumer);
}
