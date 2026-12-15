package ai.xyran.client;

import ai.xyran.client.adapter.v120.V120FabricMod;
import net.fabricmc.api.ClientModInitializer;

public final class Sharing implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        new V120FabricMod("1.2.0", "1.20.1").initialize();
    }
}
