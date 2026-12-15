package ai.xyran.common.shared;

import ai.xyran.common.protocol.ProtocolConstants;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.Iterator;
import javax.imageio.IIOImage;
import javax.imageio.ImageIO;
import javax.imageio.ImageWriteParam;
import javax.imageio.ImageWriter;
import javax.imageio.stream.ImageOutputStream;

/**
 * Scales captured game frames to <=800px width and compresses them as JPEG within 160 KB.
 * Handles both ARGB (modern NativeImage.getPixel) and ABGR (legacy NativeImage.getPixelRGBA).
 */
public final class ImageEncoder {
    @FunctionalInterface
    public interface IntPixelSource {
        int getPixel(int x, int y);
    }

    private ImageEncoder() {}

    /**
     * Convert Minecraft legacy NativeImage ABGR packed int (0xAABBGGRR) to Java BufferedImage ARGB (0xAARRGGBB).
     */
    public static int abgrToArgb(int abgr) {
        int a = (abgr >>> 24) & 0xFF;
        int b = (abgr >>> 16) & 0xFF;
        int g = (abgr >>> 8) & 0xFF;
        int r = abgr & 0xFF;
        return (a << 24) | (r << 16) | (g << 8) | b;
    }

    public static BufferedImage scaleToRgb(int width, int height, IntPixelSource source, boolean abgrInput) {
        if (width <= 0 || height <= 0) return null;
        int targetW = Math.min(width, 800);
        int targetH = Math.max(1, (int) Math.round(height * (targetW / (double) width)));
        BufferedImage scaled = new BufferedImage(targetW, targetH, BufferedImage.TYPE_INT_RGB);
        for (int y = 0; y < targetH; y++) {
            int sy = Math.min(height - 1, (int) ((long) y * height / targetH));
            for (int x = 0; x < targetW; x++) {
                int sx = Math.min(width - 1, (int) ((long) x * width / targetW));
                int raw = source.getPixel(sx, sy);
                int argb = abgrInput ? abgrToArgb(raw) : raw;
                scaled.setRGB(x, y, argb);
            }
        }
        return scaled;
    }

    public static byte[] encodeBoundedJpeg(BufferedImage img) throws IOException {
        if (img == null) return new byte[0];
        byte[] jpeg = encodeJpeg(img, 0.78f);
        if (jpeg.length > ProtocolConstants.MAX_JPEG_BYTES) {
            jpeg = encodeJpeg(img, 0.58f);
        }
        if (jpeg.length == 0 || jpeg.length > ProtocolConstants.MAX_JPEG_BYTES) {
            return new byte[0];
        }
        return jpeg;
    }

    public static byte[] encodeJpeg(BufferedImage img, float quality) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(32768);
        Iterator<ImageWriter> writers = ImageIO.getImageWritersByFormatName("jpg");
        if (!writers.hasNext()) return new byte[0];
        ImageWriter writer = writers.next();
        try (ImageOutputStream ios = ImageIO.createImageOutputStream(out)) {
            writer.setOutput(ios);
            ImageWriteParam param = writer.getDefaultWriteParam();
            if (param.canWriteCompressed()) {
                param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
                param.setCompressionQuality(quality);
            }
            writer.write(null, new IIOImage(img, null, null), param);
        } finally {
            writer.dispose();
        }
        return out.toByteArray();
    }
}
