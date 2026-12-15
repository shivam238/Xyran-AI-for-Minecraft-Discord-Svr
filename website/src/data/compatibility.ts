// Auto-generated from compatibility/versions.json and compatibility/test-matrix/matrix.json.
// Run: python3 release-tools/sync-website-catalog.py

export interface McTargetInfo {
  mcVersion: string;
  mcProtocol: number;
  family: string;
  unobfuscated: boolean;
  javaMin: number;
  serverJavaMin: number;
  clientJavaMin: number;
  paperBuild: number;
  fabricLoaderMin: string;
  fabricLoaderPinned: string;
  fabricApiVersion: string;
  viaVersionMin: string;
  viaBackwardsMin: string;
  bridgeJar: string;
  sharingJar: string;
  bridgeSha256: string;
  sharingSha256: string;
  serverStatus: string;
  clientStatus: string;
  serverVerification: string;
  clientVerification: string;
  limitations: string[];
}

export interface CompatibilityPair {
  serverMc: string;
  clientMc: string;
  direction: string;
  translator: string;
  loginOk: boolean;
  pluginChannelOk: boolean;
  status: string;
  notes: string;
}

export const CATALOG_META = {
  "schemaVersion": 1,
  "edition": "community",
  "xyranAppVersion": "0.2.0",
  "xyranProtocol": 1,
  "bridgeVersion": "2.3.0",
  "sharingVersion": "1.2.0",
  "defaultTarget": "26.3"
} as const;

export const MC_TARGETS: McTargetInfo[] = [
  {
    "mcVersion": "26.3",
    "mcProtocol": 777,
    "family": "26.x",
    "unobfuscated": true,
    "javaMin": 25,
    "serverJavaMin": 25,
    "clientJavaMin": 25,
    "paperBuild": 277,
    "fabricLoaderMin": "0.19.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.169.4+26.3",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-26.3.jar",
    "sharingJar": "XyranSharing-26.3.jar",
    "bridgeSha256": "fc4259321a3f5a9fb8960a021ca5d8a1b33cd329c2a2c81b168d0b91abe4e92f",
    "sharingSha256": "2f061859707ef28fcfa22c5b8f4e54aa51d5c9a63289f0f890aed79a3784c803",
    "serverStatus": "supported",
    "clientStatus": "supported",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "26.2",
    "mcProtocol": 776,
    "family": "26.x",
    "unobfuscated": true,
    "javaMin": 25,
    "serverJavaMin": 25,
    "clientJavaMin": 25,
    "paperBuild": 135,
    "fabricLoaderMin": "0.19.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.161.2+26.2",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-26.2.jar",
    "sharingJar": "XyranSharing-26.2.jar",
    "bridgeSha256": "9e732fe71359795d8b01a541729dbc0edec1f6ca966fc62e1c2b119ce79b340d",
    "sharingSha256": "4343fdf01883ef09a8ddc0216c4e49e0bdf8333a8a65494b4a7863e6c3ee6318",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "26.1.2",
    "mcProtocol": 775,
    "family": "26.x",
    "unobfuscated": true,
    "javaMin": 25,
    "serverJavaMin": 25,
    "clientJavaMin": 25,
    "paperBuild": 74,
    "fabricLoaderMin": "0.19.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.155.5+26.1.2",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-26.1.2.jar",
    "sharingJar": "XyranSharing-26.1.2.jar",
    "bridgeSha256": "47d703648767649efcff80dd520e02957cf8e53d6ca9d3e9bea5dca22a511502",
    "sharingSha256": "c38e439b2174602ea564ead6015e0d28dad03fd3c37552fd76f7bf8ba56f51ce",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "1.21.11",
    "mcProtocol": 774,
    "family": "1.21.x",
    "unobfuscated": false,
    "javaMin": 21,
    "serverJavaMin": 21,
    "clientJavaMin": 21,
    "paperBuild": 133,
    "fabricLoaderMin": "0.16.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.141.7+1.21.11",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-1.21.11.jar",
    "sharingJar": "XyranSharing-1.21.11.jar",
    "bridgeSha256": "04bfc051607395148ceb77ac8f094075d2aa78246f51abd7940903799aa83efb",
    "sharingSha256": "412bfca79c41be62cfb5547cf52dc3e62af5a3e526fc9aa4b9e93c9450b9ebaa",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "1.21.8",
    "mcProtocol": 772,
    "family": "1.21.x",
    "unobfuscated": false,
    "javaMin": 21,
    "serverJavaMin": 21,
    "clientJavaMin": 21,
    "paperBuild": 60,
    "fabricLoaderMin": "0.16.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.136.1+1.21.8",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-1.21.8.jar",
    "sharingJar": "XyranSharing-1.21.8.jar",
    "bridgeSha256": "2c39364a8f6fea3e3acd150134a084c9c3440bbf3e758b17cee7868a9b08fe04",
    "sharingSha256": "ce37b15988d1bc49b0d4ba1dadc160405793e725dbebdfee489e0972e0bf8dd9",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "1.21.4",
    "mcProtocol": 769,
    "family": "1.21.x",
    "unobfuscated": false,
    "javaMin": 21,
    "serverJavaMin": 21,
    "clientJavaMin": 21,
    "paperBuild": 232,
    "fabricLoaderMin": "0.16.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.119.4+1.21.4",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-1.21.4.jar",
    "sharingJar": "XyranSharing-1.21.4.jar",
    "bridgeSha256": "d7e302869b467bb458135cd1ef8ca42916e65c7879d9f708b763f3332ffc1cf1",
    "sharingSha256": "f94db894bef358d85d70e361a5cb851f682c87e753807b9ffc1d2d0eef2c25a9",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "1.21.1",
    "mcProtocol": 767,
    "family": "1.21.x",
    "unobfuscated": false,
    "javaMin": 21,
    "serverJavaMin": 21,
    "clientJavaMin": 21,
    "paperBuild": 133,
    "fabricLoaderMin": "0.16.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.116.19+1.21.1",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-1.21.1.jar",
    "sharingJar": "XyranSharing-1.21.1.jar",
    "bridgeSha256": "2f1e3a32c681f873e394a1ffc6769476c88da80c721c451ed61fdfcc65dc8f2c",
    "sharingSha256": "bd7c9c9587129f519711a7991d78820deaad2f2aefcd1f3f63540a5d523d24cc",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": []
  },
  {
    "mcVersion": "1.20.1",
    "mcProtocol": 763,
    "family": "1.20.x",
    "unobfuscated": false,
    "javaMin": 17,
    "serverJavaMin": 17,
    "clientJavaMin": 17,
    "paperBuild": 196,
    "fabricLoaderMin": "0.16.0",
    "fabricLoaderPinned": "0.20.1",
    "fabricApiVersion": "0.92.13+1.20.1",
    "viaVersionMin": "5.13.0",
    "viaBackwardsMin": "5.13.0",
    "bridgeJar": "XyranBridge-1.20.1.jar",
    "sharingJar": "XyranSharing-1.20.1.jar",
    "bridgeSha256": "47a24e5b79ab855b035bf2ce742b4e7b9664068f64e8ed91859d5203bd5d58ae",
    "sharingSha256": "79952d37023c594dce0782abd9124e1c5a55cbf7ee9517706f98ec1b50c34b4e",
    "serverStatus": "experimental",
    "clientStatus": "experimental",
    "serverVerification": "server_and_wire_verified",
    "clientVerification": "compiled_and_wire_verified",
    "limitations": [
      "Uses Bukkit PluginCommand registration instead of Paper Brigadier BasicCommand"
    ]
  }
];

export const COMPATIBILITY_MATRIX: CompatibilityPair[] = [
  {
    "serverMc": "26.3",
    "clientMc": "26.3",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 26.3 protocol (777) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "26.2",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 26.2 protocol (776) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "26.1.2",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 26.1.2 protocol (775) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "1.21.11",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 1.21.11 protocol (774) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "1.21.8",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 1.21.8 protocol (772) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "1.21.4",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 1.21.4 protocol (769) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "1.21.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 1.21.1 protocol (767) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.3",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.3 booted with XyranBridge-26.3.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "26.2",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 26.2 protocol (776) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "26.1.2",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 26.1.2 protocol (775) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "1.21.11",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 1.21.11 protocol (774) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "1.21.8",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 1.21.8 protocol (772) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "1.21.4",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 1.21.4 protocol (769) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "1.21.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 1.21.1 protocol (767) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.2",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.2 booted with XyranBridge-26.2.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "26.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 26.2 protocol (776) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "26.1.2",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 26.1.2 protocol (775) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "1.21.11",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 1.21.11 protocol (774) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "1.21.8",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 1.21.8 protocol (772) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "1.21.4",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 1.21.4 protocol (769) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "1.21.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 1.21.1 protocol (767) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "26.1.2",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 26.1.2 booted with XyranBridge-26.1.2.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "26.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 26.2 protocol (776) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "26.1.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 26.1.2 protocol (775) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "1.21.11",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 1.21.11 protocol (774) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "1.21.8",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 1.21.8 protocol (772) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "1.21.4",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 1.21.4 protocol (769) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "1.21.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 1.21.1 protocol (767) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.11",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.11 booted with XyranBridge-1.21.11.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "26.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 26.2 protocol (776) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "26.1.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 26.1.2 protocol (775) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "1.21.11",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 1.21.11 protocol (774) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "1.21.8",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 1.21.8 protocol (772) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "1.21.4",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 1.21.4 protocol (769) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "1.21.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 1.21.1 protocol (767) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.8",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.8 booted with XyranBridge-1.21.8.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "26.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 26.2 protocol (776) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "26.1.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 26.1.2 protocol (775) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "1.21.11",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 1.21.11 protocol (774) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "1.21.8",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 1.21.8 protocol (772) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "1.21.4",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 1.21.4 protocol (769) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "1.21.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 1.21.1 protocol (767) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.4",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.4 booted with XyranBridge-1.21.4.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "26.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 26.2 protocol (776) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "26.1.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 26.1.2 protocol (775) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "1.21.11",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 1.21.11 protocol (774) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "1.21.8",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 1.21.8 protocol (772) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "1.21.4",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 1.21.4 protocol (769) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "1.21.1",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 1.21.1 protocol (767) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.21.1",
    "clientMc": "1.20.1",
    "direction": "older_client_to_newer_server",
    "translator": "ViaVersion + ViaBackwards",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.21.1 booted with XyranBridge-1.21.1.jar; 1.20.1 protocol (763) via ViaVersion + ViaBackwards logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "26.3",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 26.3 protocol (777) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "26.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 26.2 protocol (776) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "26.1.2",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 26.1.2 protocol (775) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "1.21.11",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 1.21.11 protocol (774) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "1.21.8",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 1.21.8 protocol (772) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "1.21.4",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 1.21.4 protocol (769) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "1.21.1",
    "direction": "newer_client_to_older_server",
    "translator": "ViaVersion",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 1.21.1 protocol (767) via ViaVersion logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  },
  {
    "serverMc": "1.20.1",
    "clientMc": "1.20.1",
    "direction": "native",
    "translator": "native",
    "loginOk": true,
    "pluginChannelOk": true,
    "status": "wire_verified",
    "notes": "Paper 1.20.1 booted with XyranBridge-1.20.1.jar; 1.20.1 protocol (763) native logged in, entered Play, and received signed xyran:vision_key HMAC offer."
  }
];
