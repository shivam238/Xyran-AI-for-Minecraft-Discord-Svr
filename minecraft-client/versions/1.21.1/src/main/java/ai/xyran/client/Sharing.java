package ai.xyran.client;

import ai.xyran.client.adapter.v121.V121FabricMod;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.platform.NativeImage;
import net.fabricmc.api.ClientModInitializer;
import net.minecraft.client.Screenshot;

public final class Sharing implements ClientModInitializer {
    @Override
    public void onInitializeClient() {
        new V121FabricMod("1.2.0", "1.21.1", (mc, consumer) -> {
            RenderTarget target = mc.getMainRenderTarget();
            if (target == null) return;
            NativeImage image = Screenshot.takeScreenshot(target);
            consumer.accept(image.getWidth(), image.getHeight(), image::getPixelRGBA, true, image);
        }).initialize();
    }
}
