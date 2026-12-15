package ai.xyran.common.compatibility;

import ai.xyran.common.protocol.ProtocolConstants;

/**
 * Independent component and target version descriptor.
 */
public final class XyranVersionInfo {
    public final String component;
    public final String xyranVersion;
    public final String mcVersion;
    public final int protocolVersion;

    public XyranVersionInfo(String component, String xyranVersion, String mcVersion) {
        this.component = component;
        this.xyranVersion = xyranVersion;
        this.mcVersion = mcVersion;
        this.protocolVersion = ProtocolConstants.XYRAN_PROTOCOL_VERSION;
    }
}
