package ai.xyran.client.adapter.v26;

import ai.xyran.client.common.ClientAdapter;
import ai.xyran.client.common.SharingClientCore;
import ai.xyran.common.compatibility.XyranVersionInfo;
import ai.xyran.common.protocol.ProtocolConstants;
import com.mojang.blaze3d.pipeline.RenderTarget;
import java.nio.charset.StandardCharsets;
import java.util.function.Function;
import net.fabricmc.fabric.api.client.message.v1.ClientSendMessageEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayConnectionEvents;
import net.fabricmc.fabric.api.client.networking.v1.ClientPlayNetworking;
import net.fabricmc.fabric.api.networking.v1.PayloadTypeRegistry;
import net.minecraft.client.Minecraft;
import net.minecraft.client.Screenshot;
import net.minecraft.network.RegistryFriendlyByteBuf;
import net.minecraft.network.chat.Component;
import net.minecraft.network.codec.StreamCodec;
import net.minecraft.network.protocol.common.custom.CustomPacketPayload;
import net.minecraft.resources.Identifier;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.HitResult;

/**
 * Shared Fabric 26.x bootstrap parameterized by RenderTarget accessor.
 */
public final class V26FabricMod implements ClientAdapter {
    private final Function<Minecraft, RenderTarget> renderTargetFn;
    private final SharingClientCore core;

    public V26FabricMod(String xyranVersion, String mcVersion, Function<Minecraft, RenderTarget> renderTargetFn) {
        this.renderTargetFn = renderTargetFn;
        this.core = new SharingClientCore(this, new XyranVersionInfo("sharing", xyranVersion, mcVersion));
    }

    private record VisionKeyPayload(String key) implements CustomPacketPayload {
        static final Type<VisionKeyPayload> ID = new Type<>(
            Identifier.fromNamespaceAndPath(ProtocolConstants.VISION_CHANNEL_NAMESPACE, ProtocolConstants.VISION_CHANNEL_PATH)
        );
        static final StreamCodec<RegistryFriendlyByteBuf, VisionKeyPayload> CODEC = StreamCodec.of(
            (buf, payload) -> buf.writeBytes(payload.key().getBytes(StandardCharsets.US_ASCII)),
            buf -> {
                byte[] bytes = new byte[Math.min(buf.readableBytes(), ProtocolConstants.MAX_PLUGIN_PAYLOAD_BYTES)];
                buf.readBytes(bytes);
                return new VisionKeyPayload(new String(bytes, StandardCharsets.US_ASCII).strip());
            }
        );

        @Override
        public Type<? extends CustomPacketPayload> type() {
            return ID;
        }
    }

    private record CapabilityPayload(String json) implements CustomPacketPayload {
        static final Type<CapabilityPayload> ID = new Type<>(
            Identifier.fromNamespaceAndPath(ProtocolConstants.VISION_CHANNEL_NAMESPACE, ProtocolConstants.CAPABILITY_CHANNEL_PATH)
        );
        static final StreamCodec<RegistryFriendlyByteBuf, CapabilityPayload> CODEC = StreamCodec.of(
            (buf, payload) -> buf.writeBytes(payload.json().getBytes(StandardCharsets.UTF_8)),
            buf -> {
                byte[] bytes = new byte[Math.min(buf.readableBytes(), ProtocolConstants.MAX_PLUGIN_PAYLOAD_BYTES)];
                buf.readBytes(bytes);
                return new CapabilityPayload(new String(bytes, StandardCharsets.UTF_8).strip());
            }
        );

        @Override
        public Type<? extends CustomPacketPayload> type() {
            return ID;
        }
    }

    public void initialize() {
        PayloadTypeRegistry.clientboundPlay().register(VisionKeyPayload.ID, VisionKeyPayload.CODEC);
        PayloadTypeRegistry.serverboundPlay().register(CapabilityPayload.ID, CapabilityPayload.CODEC);
        ClientPlayNetworking.registerGlobalReceiver(
            VisionKeyPayload.ID,
            (payload, context) -> core.onVisionOfferReceived(payload.key())
        );
        ClientPlayConnectionEvents.JOIN.register((handler, sender, client) -> {
            try {
                if (ClientPlayNetworking.canSend(CapabilityPayload.ID)) {
                    ClientPlayNetworking.send(new CapabilityPayload(core.buildCapabilities().toJson()));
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
        RenderTarget target = renderTargetFn.apply(mc);
        if (target == null) return;
        Screenshot.takeScreenshot(
            target,
            image -> consumer.accept(image.getWidth(), image.getHeight(), image::getPixel, false, image)
        );
    }
}
