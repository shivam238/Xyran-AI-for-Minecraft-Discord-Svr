package ai.xyran.client;

import ai.xyran.client.adapter.v26.V26FabricMod;
import net.fabricmc.api.ClientModInitializer;

public final class Sharing implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        new V26FabricMod("1.2.0", "26.2", mc -> mc.gameRenderer != null ? mc.gameRenderer.mainRenderTarget() : null)
            .initialize();
    }
}
