import type { Config } from "./chat";
export { visionPlayer } from "./community";

export function editionInstallId(env: Config): string {
  return env.INSTALL_ID || "xyran-community";
}

export function editionSpeakerHint(): string {
  return "river";
}

export function editionOpenRouterReferer(): string | undefined {
  return undefined;
}
