"""Independent A/B installation isolation & lifecycle acceptance matrix using real workerd + dist/worker.mjs."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fixtures.synthetic_env import create_ed25519_keypair, create_paper_server_fixture
from updater import release


class ABRuntimeIsolationTests(unittest.TestCase):
    def test_independent_ab_deployments_isolation_update_and_monitoring_revocation(self) -> None:
        workerd = ROOT / "worker/node_modules/.bin/workerd"
        worker_mjs = ROOT / "dist/worker.mjs"
        self.assertTrue(workerd.is_file(), "workerd binary must exist")
        self.assertTrue(worker_mjs.is_file(), "dist/worker.mjs must exist")

        with tempfile.TemporaryDirectory(prefix="xyran-ab-test-") as td:
            base = Path(td)
            # 1. Create two independent local installation folders A and B from the same release
            srv_a = create_paper_server_fixture(base / "srvA", with_existing_discordsrv=True)
            srv_b = create_paper_server_fixture(base / "srvB", with_existing_discordsrv=True)
            for srv, idx in ((srv_a, "1"), (srv_b, "2")):
                (srv / "plugins/XyranBridge").mkdir(parents=True, exist_ok=True)
                (srv / "plugins/XyranBridge.jar").write_bytes((ROOT / "dist/XyranBridge.jar").read_bytes())
                (srv / "plugins/XyranBridge/bridge.key").write_text(idx * 64, encoding="utf-8")
                (srv / "plugins/XyranBridge/vision.key").write_text(chr(ord(idx) + 2) * 64, encoding="utf-8")
                (srv / ".xyran").mkdir(exist_ok=True)
                (srv / ".xyran/receipt.json").write_text(
                    json.dumps({"install_id": idx * 32, "version": "0.1.0", "account": "9" * 32}),
                    encoding="utf-8",
                )

            # 2. Run both A and B inside real workerd with separate SQLite DO namespaces & credentials
            (base / "data-a").mkdir()
            (base / "data-b").mkdir()
            shutil.copyfile(worker_mjs, base / "worker.mjs")

            (base / "discord_mock.js").write_text(
                """
export default {
  async fetch(request) {
    return Response.json({ id: "999999999999999999" });
  }
};
""",
                encoding="utf-8",
            )

            (base / "ab_harness.js").write_text(
                """
import worker, { Xyran } from "./worker.mjs";

const cfgA = {
  INSTALL_ID: "1".repeat(32),
  PAPER_KEY: "1".repeat(64),
  VISION_KEY: "3".repeat(64),
  MONITOR_KEY: "5".repeat(64),
  ACTIVE: "true",
  GENERATION: "1",
  DISCORD_TOKEN: "mockA",
  BOT_ID: "111111111111111111",
  BRIDGE: "222222222222222222",
  OWNER_ID: "333333333333333333",
  GUILD: "444444444444444444",
  CHANNEL: "555555555555555555",
  TRIGGER: "xyran",
  MODEL: "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
  CONTEXT: 3000, OUTPUT: 128, DAILY: 200, DAYS: 7, BUDGET: 7800,
};

const cfgB = {
  INSTALL_ID: "2".repeat(32),
  PAPER_KEY: "2".repeat(64),
  VISION_KEY: "4".repeat(64),
  MONITOR_KEY: "6".repeat(64),
  ACTIVE: "true",
  GENERATION: "1",
  DISCORD_TOKEN: "mockB",
  BOT_ID: "611111111111111111",
  BRIDGE: "622222222222222222",
  OWNER_ID: "633333333333333333",
  GUILD: "644444444444444444",
  CHANNEL: "655555555555555555",
  TRIGGER: "xyran",
  MODEL: "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
  CONTEXT: 3000, OUTPUT: 128, DAILY: 200, DAYS: 7, BUDGET: 7800,
};

export class XyranA extends Xyran {
  constructor(ctx, env) { super(ctx, { ...env, ...cfgA }); }
  setMonitorKey(k) { this.env.MONITOR_KEY = k; }
  writeMemory(actor, text) {
    this.db.finish({ id: "mem-" + actor, actor, prompt: "hi", time: Date.now() }, "sent", text);
  }
  readMemory(actor) {
    return this.db.context(Date.now(), this.env, actor);
  }
}

export class XyranB extends Xyran {
  constructor(ctx, env) { super(ctx, { ...env, ...cfgB }); }
  readMemory(actor) {
    return this.db.context(Date.now(), this.env, actor);
  }
}

export default {
  async test(_, env) {
    // A verifies with A's PAPER_KEY, rejects B's PAPER_KEY
    const verifyA = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/verify", {
        headers: { Authorization: "Bearer " + cfgA.PAPER_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgA }
    );
    if (verifyA.status !== 200) throw Error("A verify failed");
    const bodyA = await verifyA.json();
    if (bodyA.install_id !== cfgA.INSTALL_ID) throw Error("A install_id mismatch");

    const crossAB = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/verify", {
        headers: { Authorization: "Bearer " + cfgB.PAPER_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgA }
    );
    if (crossAB.status !== 404) throw Error("Cross-installation Paper key leaked");

    // Memory isolation: A stores a conversation turn; B cannot read it
    const stubA = env.SMP_A.getByName(cfgA.INSTALL_ID);
    const stubB = env.SMP_B.getByName(cfgB.INSTALL_ID);
    await stubA.writeMemory("m:alice", "Secret A reply");
    const memA = await stubA.readMemory("m:alice");
    const memB = await stubB.readMemory("m:alice");
    if (memA.length !== 2 || memB.length !== 0) throw Error("SQLite memory leaked between A and B");

    // Monitoring status on A and B with respective MONITOR_KEYs, cross-keys fail
    const statusA = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgA.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgA }
    );
    const statusB = await worker.fetch(
      new Request("https://xyran-b.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgB.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_B, ...cfgB }
    );
    if (statusA.status !== 200 || statusB.status !== 200) throw Error("Status endpoints failed");
    if ((await statusA.json()).install_id === (await statusB.json()).install_id) throw Error("IDs collided");

    const crossMon = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgB.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgA }
    );
    if (crossMon.status !== 404) throw Error("Cross-installation monitor key accepted");

    // Revoking MONITOR_KEY on A disables A's status endpoint (404) while A's /verify & B's /status continue working
    await stubA.setMonitorKey(undefined);
    const cfgARevoked = { ...cfgA, MONITOR_KEY: undefined };
    const statusARevoked = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgA.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgARevoked }
    );
    if (statusARevoked.status !== 404) throw Error("Revoked monitoring still active");

    const verifyAfterRevoke = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/verify", {
        headers: { Authorization: "Bearer " + cfgA.PAPER_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgARevoked }
    );
    if (verifyAfterRevoke.status !== 200) throw Error("Xyran broke after monitoring revocation");

    const statusBStillUp = await worker.fetch(
      new Request("https://xyran-b.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgB.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_B, ...cfgB }
    );
    if (statusBStillUp.status !== 200) throw Error("Revoking A affected B");

    // Restore A monitor key, connect Paper WebSocket to A without affecting B (B remains offline)
    await stubA.setMonitorKey(cfgA.MONITOR_KEY);
    const wsRespA = await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/paper/v1", {
        headers: { Upgrade: "websocket", Authorization: "Bearer " + cfgA.PAPER_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgA }
    );
    if (wsRespA.status !== 101) throw Error("WS A failed");
    wsRespA.webSocket.accept();
    const stA = await (await worker.fetch(
      new Request("https://xyran-a.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgA.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_A, ...cfgA }
    )).json();
    const stB = await (await worker.fetch(
      new Request("https://xyran-b.test.workers.dev/community/v1/status", {
        headers: { Authorization: "Bearer " + cfgB.MONITOR_KEY },
      }),
      { ...env, SMP: env.SMP_B, ...cfgB }
    )).json();
    if (!stA.bridge || stB.bridge) throw Error("Bridge state leaked between A and B");
    wsRespA.webSocket.close();
  }
};
""",
                encoding="utf-8",
            )

            (base / "ab.capnp").write_text(
                """
using Workerd = import "/workerd/workerd.capnp";
const config :Workerd.Config = (
  services = [
    (name="dataA", disk=(path="data-a", writable=true)),
    (name="discordMock", worker=(
      compatibilityDate="2026-06-01",
      modules=[(name="discord_mock.js", esModule=embed "discord_mock.js")]
    )),
    (name="abTest", worker=(
      globalOutbound="discordMock",
      compatibilityDate="2026-06-01",
      modules=[
        (name="ab_harness.js", esModule=embed "ab_harness.js"),
        (name="worker.mjs", esModule=embed "worker.mjs")
      ],
      bindings=[
        (name="SMP_A", durableObjectNamespace="XyranA"),
        (name="SMP_B", durableObjectNamespace="XyranB")
      ],
      durableObjectNamespaces=[
        (className="XyranA", uniqueKey="instA", enableSql=true),
        (className="XyranB", uniqueKey="instB", enableSql=true)
      ],
      durableObjectStorage=(localDisk="dataA")
    ))
  ]
);
""",
                encoding="utf-8",
            )

            proc = subprocess.run(
                [str(workerd), "test", str(base / "ab.capnp")],
                cwd=base,
                capture_output=True,
                text=True,
                timeout=30,
            )
            self.assertEqual(proc.returncode, 0, msg=f"workerd A/B test failed:\n{proc.stdout}\n{proc.stderr}")

            # 3. Signed update on A (0.1.0 -> 0.2.0) does NOT alter B (remains 0.1.0)
            priv, pub = create_ed25519_keypair(base / "keys")
            rel_dir = base / "rel-0.2.0"
            rel_dir.mkdir()
            (rel_dir / "worker.mjs").write_bytes(worker_mjs.read_bytes())
            (rel_dir / "XyranBridge.jar").write_bytes(b"BRIDGE-0.2.0")
            (rel_dir / "XyranSharing.jar").write_bytes(b"SHARING-0.2.0")
            self.assertEqual(
                release.main([
                    "sign",
                    "--release-dir", str(rel_dir),
                    "--private-key", str(priv),
                    "--version", "0.2.0",
                    "--channel", "stable",
                    "--protocol", "1",
                    "--notes", "Upgrade A only",
                ]),
                0,
            )
            self.assertEqual(
                release.main([
                    "apply",
                    "--release-dir", str(rel_dir),
                    "--target-dir", str(srv_a),
                    "--public-key", str(pub),
                    "--layout", "server",
                ]),
                0,
            )
            self.assertEqual((srv_a / "plugins/XyranBridge.jar").read_bytes(), b"BRIDGE-0.2.0")
            self.assertEqual((srv_b / "plugins/XyranBridge.jar").read_bytes(), (ROOT / "dist/XyranBridge.jar").read_bytes())
            self.assertEqual(json.loads((srv_a / ".xyran/receipt.json").read_text())["version"], "0.2.0")
            self.assertEqual(json.loads((srv_b / ".xyran/receipt.json").read_text())["version"], "0.1.0")


if __name__ == "__main__":
    unittest.main()
