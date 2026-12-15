package ai.xyran.client;

import ai.xyran.client.adapter.v12111.V12111FabricMod;
import com.mojang.blaze3d.pipeline.RenderTarget;
import net.fabricmc.api.ClientModInitializer;
import net.minecraft.client.Screenshot;

public final class Sharing implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        new V12111FabricMod("1.2.0", "1.21.11", (mc, consumer) -> {
            RenderTarget target = mc.getMainRenderTarget();
            if (target == null) return;
            Screenshot.takeScreenshot(
                target,
                image -> consumer.accept(image.getWidth(), image.getHeight(), image::getPixel, false, image)
            );
        }).initialize();
    }
}
