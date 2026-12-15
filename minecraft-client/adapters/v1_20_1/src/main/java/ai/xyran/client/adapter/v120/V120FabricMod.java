package ai.xyran.client.adapter.v120;

import ai.xyran.client.common.ClientAdapter;
import ai.xyran.client.common.SharingClientCore;
import ai.xyran.common.compatibility.XyranVersionInfo;
import ai.xyran.common.protocol.ProtocolConstants;
import com.mojang.blaze3d.pipeline.RenderTarget;
import com.mojang.blaze3d.platform.NativeImage;
import java.nio.charset.StandardCharsets;
import net.fabricmc.fabric.api.client.message.v1.ClientSendMessageEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.networking.v1.PacketByteBufs;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.network.FriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;

/**
 * Shared Fabric 1.20.1 adapter using PacketByteBufs + legacy ResourceLocation channels.
 */
public final class V120FabricMod implements ClientAdapter {
    private static final ResourceLocation VISION_CHANNEL = new ResourceLocation(
        ProtocolConstants.VISION_CHANNEL_NAMESPACE, ProtocolConstants.VISION_CHANNEL_PATH
    );
    private static final ResourceLocation CAPABILITY_CHANNEL = new ResourceLocation(
        ProtocolConstants.VISION_CHANNEL_NAMESPACE, ProtocolConstants.CAPABILITY_CHANNEL_PATH
    );

    private final SharingClientCore core;

    public V120FabricMod(String xyranVersion, String mcVersion) {
        this.core = new SharingClientCore(this, new XyranVersionInfo("sharing", xyranVersion, mcVersion));
    }

    public void initialize() {
        ClientPlayNetworking.registerGlobalReceiver(VISION_CHANNEL, (client, handler, buf, responseSender) -> {
            byte[] bytes = new byte[Math.min(buf.readableBytes(), ProtocolConstants.MAX_PLUGIN_PAYLOAD_BYTES)];
            buf.readBytes(bytes);
            String payload = new String(bytes, StandardCharsets.US_ASCII).strip();
            client.execute(() -> core.onVisionOfferReceived(payload));
        });
        ClientPlayConnectionEvents.JOIN.register((handler, sender, client) -> {
            try {
                if (ClientPlayNetworking.canSend(CAPABILITY_CHANNEL)) {
                    FriendlyByteBuf out = PacketByteBufs.create();
                    out.writeBytes(core.buildCapabilities().toJson().getBytes(StandardCharsets.UTF_8));
                    ClientPlayNetworking.send(CAPABILITY_CHANNEL, out);
                }
            } catch (RuntimeException ignored) {
                // Optional capability channel; never block v1 gameplay
            }
        });
        ClientPlayConnectionEvents.DISCONNECT.register((handler, client) -> core.onDisconnect());
        ClientSendMessageEvents.ALLOW_CHAT.register(core::onAllowOutgoingChat);
        ClientSendMessageEvents.CHAT.register(core::onOutgoingChatSent);
    }

    @Override
    public void sendSystemMessage(String text) {
        var player = Minecraft.getInstance().player;
        if (player != null) {
            player.sendSystemMessage(Component.literal(text));
        }
    }

    @Override
    public String getPlayerName() {
        var player = Minecraft.getInstance().player;
        return player != null ? player.getScoreboardName() : null;
    }

    @Override
    public Object getConnectionToken() {
        return Minecraft.getInstance().getConnection();
    }

    @Override
    public boolean isInWorld() {
        return Minecraft.getInstance().level != null;
    }

    @Override
    public String getTargetBlockState() {
        Minecraft mc = Minecraft.getInstance();
        if (mc.level != null && mc.hitResult instanceof BlockHitResult hit && hit.getType() == HitResult.Type.BLOCK) {
            return mc.level.getBlockState(hit.getBlockPos()).toString();
        }
        return "";
    }

    @Override
    public void executeOnRenderThread(Runnable task) {
        Minecraft.getInstance().execute(task);
    }

    @Override
    public void captureMainRenderTarget(FrameConsumer consumer) {
        Minecraft mc = Minecraft.getInstance();
        RenderTarget target = mc.getMainRenderTarget();
        if (target == null) return;
        NativeImage image = Screenshot.takeScreenshot(target);
        consumer.accept(image.getWidth(), image.getHeight(), image::getPixelRGBA, true, image);
    }
}
