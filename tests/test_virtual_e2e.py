"""Virtual End-to-End integration test:
- Real workerd HTTP/WS server running dist/worker.mjs
- Real Java ai.xyran.Link (from dist/XyranBridge.jar) connecting over TCP WebSocket /paper/v1
- Virtual Discord Gateway (WebSocketPair), Virtual Discord REST, and Virtual Gemini API
- Tests DiscordSRV MC->Discord->AI->Paper->Discord round trip, Paper-offline Discord AI,
  Vision HMAC grant upload -> multimodal synthesis, and compiled Linux ELF binary smoke checks.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _snowflake(offset_ms: int = 0) -> str:
    ms = int(time.time() * 1000) + offset_ms
    val = (ms - 1420070400000) << 22
    return str(val | 1)


class VirtualEndToEndTests(unittest.TestCase):
    def test_virtual_stack_workerd_java_link_discord_gateway_and_offline_paper(self) -> None:
        workerd = ROOT / "worker/node_modules/.bin/workerd"
        worker_mjs = ROOT / "dist/worker.mjs"
        bridge_jar = ROOT / "dist/XyranBridge.jar"
        self.assertTrue(workerd.is_file())
        self.assertTrue(worker_mjs.is_file())
        self.assertTrue(bridge_jar.is_file())

        # Locate Gson JAR from public Gradle dependency cache or local disposable test libraries (never personal server folders)
        gson_jars = sorted(
            (ROOT / "tests/mcserver-for-testing/libraries").rglob("gson-*.jar")
        ) or sorted(
            (ROOT / ".build").rglob("gson-*.jar")
        ) or sorted(
            (Path.home() / ".gradle/caches/modules-2/files-2.1/com.google.code.gson/gson").rglob("gson-*.jar")
        )
        if not gson_jars:
            self.skipTest("Gson classpath JAR not available for Java Link harness")

        port = _free_port()
        with tempfile.TemporaryDirectory(prefix="xyran-e2e-") as td:
            base = Path(td)
            (base / "data").mkdir()
            (base / "data-vc").mkdir()
            (base / "worker.mjs").write_bytes(worker_mjs.read_bytes())

            paper_key = "a" * 64
            vision_key = "b" * 64
            monitor_key = "c" * 64
            install_id = "d" * 32
            bot_id = "111111111111111111"
            bridge_id = "222222222222222222"
            owner_id = "333333333333333333"
            guild_id = "444444444444444444"
            channel_id = "555555555555555555"

            # Virtual Discord Gateway + REST + Virtual Gemini AI Durable Object inside workerd
            (base / "virtual_cloud.js").write_text(
                """
import { DurableObject } from "cloudflare:workers";

export class VirtualCloud extends DurableObject {
  gatewaySocket = null;
  postedMessages = [];
  aiCalls = [];
  identifySeen = false;

  async fetch(request) {
    const url = new URL(request.url);

    // Control plane for our Python E2E test driver (via special host control.virtual.local)
    if (url.hostname === "control.virtual.local") {
      if (url.pathname === "/state") {
        return Response.json({
          identifySeen: this.identifySeen,
          gatewayConnected: !!this.gatewaySocket,
          postedMessages: this.postedMessages,
          aiCalls: this.aiCalls,
        });
      }
      if (url.pathname === "/inject" && request.method === "POST") {
        if (!this.gatewaySocket) return Response.json({ ok: false, reason: "gateway not connected" }, { status: 503 });
        const msg = await request.json();
        this.gatewaySocket.send(JSON.stringify({
          op: 0,
          t: "MESSAGE_CREATE",
          s: 2,
          d: msg,
        }));
        return Response.json({ ok: true });
      }
      return new Response(null, { status: 404 });
    }

    // Virtual Discord Gateway WebSocket
    if (url.hostname === "gateway.discord.gg" && request.headers.get("Upgrade") === "websocket") {
      const pair = new WebSocketPair();
      const [client, server] = Object.values(pair);
      server.accept();
      this.gatewaySocket = server;
      server.addEventListener("message", (ev) => {
        const pkt = JSON.parse(String(ev.data));
        if (pkt.op === 2) {
          this.identifySeen = true;
          server.send(JSON.stringify({
            op: 0,
            t: "READY",
            s: 1,
            d: {
              session_id: "virtual-sess-1",
              resume_gateway_url: "wss://gateway.discord.gg",
              user: { id: "111111111111111111" },
            },
          }));
        } else if (pkt.op === 1) {
          server.send(JSON.stringify({ op: 11 }));
        }
      });
      server.addEventListener("close", () => {
        if (this.gatewaySocket === server) this.gatewaySocket = null;
      });
      server.send(JSON.stringify({ op: 10, d: { heartbeat_interval: 30000 } }));
      return new Response(null, { status: 101, webSocket: client });
    }

    // Virtual Discord REST POST message
    if (url.hostname === "discord.com" && url.pathname === "/api/v10/channels/555555555555555555/messages" && request.method === "POST") {
      const body = await request.json();
      this.postedMessages.push(body);
      return Response.json({ id: String(100000000000000000n + BigInt(this.postedMessages.length)) });
    }

    // Virtual Gemini API
    if (url.hostname === "generativelanguage.googleapis.com" && request.method === "POST") {
      const body = await request.json();
      const contents = body.contents || [];
      const lastText = contents[contents.length - 1]?.parts?.[0]?.text || "";
      const hasImage = contents.some(c => (c.parts || []).some(p => !!p.inlineData));
      this.aiCalls.push({ lastText, hasImage });

      if (hasImage) {
        return Response.json({
          candidates: [{ content: { parts: [{ text: "Ye ek cobblestone stone farm dikh raha hai." }] } }],
        });
      }
      if (/kitne heart/i.test(lastText)) {
        return Response.json({
          candidates: [{
            content: {
              parts: [{
                text: JSON.stringify({
                  action: "tool",
                  intent: "live",
                  tool: "stats_hearts",
                  draft: "Tere paas FACT hain bhai.",
                }),
              }],
            },
          }],
        });
      }
      if (/screen pe kya/i.test(lastText)) {
        return Response.json({
          candidates: [{
            content: {
              parts: [{
                text: JSON.stringify({
                  action: "tool",
                  intent: "live",
                  tool: "vision",
                  focus: "scene",
                }),
              }],
            },
          }],
        });
      }
      return Response.json({
        candidates: [{
          content: {
            parts: [{
              text: JSON.stringify({
                action: "reply",
                reply: "Sab badhiya chal raha hai bhai!",
                memory: null,
              }),
            }],
          },
        }],
      });
    }

    return new Response("Blocked outbound: " + url.toString(), { status: 403 });
  }
}

export default {
  async fetch(request, env) {
    return env.CLOUD.getByName("singleton").fetch(request);
  },
};
""",
                encoding="utf-8",
            )

            # Thin entrypoint wrapper wrapping dist/worker.mjs with our synthetic env + control endpoint
            (base / "entry.js").write_text(
                f"""
import worker, {{ Xyran }} from "./worker.mjs";
export {{ Xyran }};

const ENV_CFG = {{
  ACTIVE: "true",
  GENERATION: "1",
  INSTALL_ID: "{install_id}",
  PAPER_KEY: "{paper_key}",
  VISION_KEY: "{vision_key}",
  MONITOR_KEY: "{monitor_key}",
  DISCORD_TOKEN: "virtual-bot-token",
  GEMINI_API_KEY: "virtual-gemini-key",
  BOT_ID: "{bot_id}",
  BRIDGE: "{bridge_id}",
  OWNER_ID: "{owner_id}",
  GUILD: "{guild_id}",
  CHANNEL: "{channel_id}",
  TRIGGER: "xyran",
  MODEL: "@cf/meta/llama-3.1-8b-instruct-fp8-fast",
  AI_PROVIDERS: "gemini",
  GEMINI_MODEL: "gemini-2.5-flash",
  CONTEXT: 3000,
  OUTPUT: 128,
  DAYS: 7,
  DAILY: 200,
  BUDGET: 7800,
}};

export default {{
  async fetch(request, env) {{
    const url = new URL(request.url);
    if (url.pathname.startsWith("/__virtual/")) {{
      const sub = url.pathname.slice("/__virtual".length);
      return env.VC.fetch("https://control.virtual.local" + sub, {{
        method: request.method,
        headers: {{ "Content-Type": "application/json" }},
        body: request.method === "POST" ? await request.text() : undefined,
      }});
    }}
    if (url.pathname === "/__health") {{
      await env.SMP.getByName(ENV_CFG.INSTALL_ID).health();
      return Response.json({{ ok: true }});
    }}
    return worker.fetch(request, {{ ...env, ...ENV_CFG }});
  }},
}};
""",
                encoding="utf-8",
            )

            # Notice Xyran DO receives `env` bindings at construction; pass them as bindings in capnp!
            (base / "serve.capnp").write_text(
                f"""
using Workerd = import "/workerd/workerd.capnp";
const config :Workerd.Config = (
  services = [
    (name="data", disk=(path="data", writable=true)),
    (name="dataVC", disk=(path="data-vc", writable=true)),
    (name="virtualCloud", worker=(
      compatibilityDate="2026-06-01",
      modules=[(name="virtual_cloud.js", esModule=embed "virtual_cloud.js")],
      bindings=[(name="CLOUD", durableObjectNamespace="VirtualCloud")],
      durableObjectNamespaces=[(className="VirtualCloud", uniqueKey="vc")],
      durableObjectStorage=(localDisk="dataVC")
    )),
    (name="main", worker=(
      globalOutbound="virtualCloud",
      compatibilityDate="2026-06-01",
      modules=[
        (name="entry.js", esModule=embed "entry.js"),
        (name="worker.mjs", esModule=embed "worker.mjs")
      ],
      bindings=[
        (name="SMP", durableObjectNamespace="Xyran"),
        (name="VC", service="virtualCloud"),
        (name="ACTIVE", text="true"),
        (name="GENERATION", text="1"),
        (name="INSTALL_ID", text="{install_id}"),
        (name="PAPER_KEY", text="{paper_key}"),
        (name="VISION_KEY", text="{vision_key}"),
        (name="MONITOR_KEY", text="{monitor_key}"),
        (name="DISCORD_TOKEN", text="virtual-bot-token"),
        (name="GEMINI_API_KEY", text="virtual-gemini-key"),
        (name="BOT_ID", text="{bot_id}"),
        (name="BRIDGE", text="{bridge_id}"),
        (name="OWNER_ID", text="{owner_id}"),
        (name="GUILD", text="{guild_id}"),
        (name="CHANNEL", text="{channel_id}"),
        (name="TRIGGER", text="xyran"),
        (name="MODEL", text="@cf/meta/llama-3.1-8b-instruct-fp8-fast"),
        (name="AI_PROVIDERS", text="gemini"),
        (name="GEMINI_MODEL", text="gemini-2.5-flash"),
        (name="CONTEXT", json="3000"),
        (name="OUTPUT", json="128"),
        (name="DAYS", json="7"),
        (name="DAILY", json="200"),
        (name="BUDGET", json="7800")
      ],
      durableObjectNamespaces=[(className="Xyran", uniqueKey="e2e", enableSql=true)],
      durableObjectStorage=(localDisk="data")
    ))
  ],
  sockets = [
    (name="http", address="127.0.0.1:{port}", http=(), service="main")
  ]
);
""",
                encoding="utf-8",
            )

            # Compile a tiny Java Link runner using the real Link class inside dist/XyranBridge.jar!
            (base / "LinkRunner.java").write_text(
                """
package ai.xyran;
import java.net.URI;
import java.util.concurrent.CountDownLatch;

public class LinkRunner {
    public static void main(String[] args) throws Exception {
        URI uri = URI.create(args[0]);
        String key = args[1];
        CountDownLatch connected = new CountDownLatch(1);
        final Link[] holder = new Link[1];
        holder[0] = new Link(uri, key, job -> {
            if ("stats".equals(job.kind()) && "Alex".equalsIgnoreCase(job.name())) {
                holder[0].reply(job, "Alex: 9.50 hearts + 0.00 absorption, hunger 20/20, XP level 12 (40%).", null);
            } else {
                holder[0].reply(job, "Unknown query.", null);
            }
        });
        long deadline = System.currentTimeMillis() + 8000;
        while (!holder[0].online() && System.currentTimeMillis() < deadline) {
            Thread.sleep(50);
        }
        System.out.println("LINK_ONLINE=" + holder[0].online());
        System.out.flush();
        // Wait until stdin closes
        System.in.read();
        holder[0].close();
    }
}
""",
                encoding="utf-8",
            )
            classes_dir = base / "java_classes"
            classes_dir.mkdir()
            cp = os.pathsep.join([str(bridge_jar), str(gson_jars[0])])
            subprocess.run(
                ["javac", "--release", "25", "-cp", cp, "-d", str(classes_dir), str(base / "LinkRunner.java")],
                check=True,
            )

            # Start workerd serve
            srv_proc = subprocess.Popen(
                [str(workerd), "serve", str(base / "serve.capnp")],
                cwd=base,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                start_new_session=True,
            )
            java_proc = None
            try:
                base_url = f"http://127.0.0.1:{port}"
                # Wait for workerd HTTP socket
                for _ in range(50):
                    try:
                        with urlopen(f"{base_url}/__health", timeout=2) as r:
                            if r.status == 200:
                                break
                    except Exception:
                        time.sleep(0.1)
                else:
                    stderr_out = srv_proc.stderr.read() if srv_proc.poll() is not None else "still running"
                    raise AssertionError(f"workerd serve did not become ready: {stderr_out}")

                # Wait for Gateway IDENTIFY
                for _ in range(30):
                    state = json.loads(urlopen(f"{base_url}/__virtual/state").read())
                    if state["identifySeen"] and state["gatewayConnected"]:
                        break
                    time.sleep(0.1)
                self.assertTrue(state["identifySeen"], "Discord Gateway Identify was not sent")

                # Connect REAL Java ai.xyran.Link (from dist/XyranBridge.jar) over TCP WebSocket
                java_proc = subprocess.Popen(
                    ["java", "-cp", os.pathsep.join([str(classes_dir), cp]), "ai.xyran.LinkRunner", f"ws://127.0.0.1:{port}/paper/v1", paper_key],
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                line = java_proc.stdout.readline().strip()
                self.assertEqual(line, "LINK_ONLINE=true")

                # Verify /community/v1/status shows bridge=true and discord=true
                st_req = Request(f"{base_url}/community/v1/status", headers={"Authorization": f"Bearer {monitor_key}"})
                st_data = json.loads(urlopen(st_req).read())
                self.assertTrue(st_data["bridge"])
                self.assertTrue(st_data["discord"])

                # 1) DiscordSRV MC->Discord->Worker->Gemini->Java Link->Gemini->Discord round trip!
                mc_msg = {
                    "id": _snowflake(),
                    "type": 0,
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "author": {"id": bridge_id, "bot": True},
                    "content": "Alex » xyran mere kitne heart hai?",
                }
                inj_req = Request(
                    f"{base_url}/__virtual/inject",
                    data=json.dumps(mc_msg).encode(),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                urlopen(inj_req).read()

                posted = []
                for _ in range(40):
                    posted = json.loads(urlopen(f"{base_url}/__virtual/state").read())["postedMessages"]
                    if len(posted) >= 1:
                        break
                    time.sleep(0.1)
                self.assertEqual(len(posted), 1, f"Expected exactly 1 reply, got {posted}")
                self.assertIn("9.5", posted[0]["content"])
                self.assertTrue(posted[0]["enforce_nonce"])
                self.assertEqual(posted[0]["allowed_mentions"]["parse"], [])

                # 2) Real Vision HMAC upload + multimodal Gemini synthesis via /client/v1/vision (for second player River)
                exp_ts = int(time.time()) + 90
                scope = f"River.{exp_ts}.{'f'*32}"
                mac = hmac.new(vision_key.encode("ascii"), scope.encode("ascii"), hashlib.sha256).hexdigest()
                v_token = f"v1.{scope}.{mac}"
                prompt_text = "mere screen pe kya dikh raha hai?"
                probe_hex = hashlib.sha256(prompt_text.encode("utf-8")).hexdigest()

                # Client sends probe concurrently just like Sharing.java does on chat send
                import threading
                probe_status = []

                def _send_probe():
                    probe_req = Request(
                        f"{base_url}/client/v1/vision",
                        data=json.dumps({"player": "River", "probe": probe_hex}).encode(),
                        headers={"Authorization": f"Bearer {v_token}", "Content-Type": "application/json"},
                        method="POST",
                    )
                    with urlopen(probe_req) as pr:
                        probe_status.append(pr.status)

                probe_thread = threading.Thread(target=_send_probe, daemon=True)
                probe_thread.start()
                time.sleep(0.05)

                vis_msg = {
                    "id": _snowflake(50),
                    "type": 0,
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "author": {"id": bridge_id, "bot": True},
                    "content": f"River » xyran {prompt_text}",
                }
                urlopen(Request(f"{base_url}/__virtual/inject", data=json.dumps(vis_msg).encode(), headers={"Content-Type": "application/json"}, method="POST")).read()
                probe_thread.join(timeout=8)
                self.assertEqual(probe_status, [202])

                fake_jpg = base64.b64encode(b"\xff\xd8\xff\xe0" + b"0" * 160).decode("ascii")
                up_req = Request(
                    f"{base_url}/client/v1/vision",
                    data=json.dumps({"player": "River", "probe": probe_hex, "state": "Block{minecraft:cobblestone}", "image": fake_jpg}).encode(),
                    headers={"Authorization": f"Bearer {v_token}", "Content-Type": "application/json"},
                    method="POST",
                )
                with urlopen(up_req) as ur:
                    self.assertEqual(ur.status, 204)

                for _ in range(40):
                    posted = json.loads(urlopen(f"{base_url}/__virtual/state").read())["postedMessages"]
                    if len(posted) >= 2:
                        break
                    time.sleep(0.1)
                self.assertEqual(len(posted), 2)
                self.assertIn("cobblestone", posted[1]["content"].lower())

                # 3) Disconnect Java Link (Paper offline) -> Discord AI still works, live query reports offline!
                java_proc.stdin.close()
                java_proc.wait(timeout=5)
                java_proc = None
                time.sleep(0.2)
                st_off = json.loads(urlopen(st_req).read())
                self.assertFalse(st_off["bridge"])
                self.assertTrue(st_off["discord"])

                dc_msg = {
                    "id": _snowflake(100),
                    "type": 0,
                    "guild_id": guild_id,
                    "channel_id": channel_id,
                    "author": {"id": owner_id, "bot": False},
                    "content": "xyran kaise ho?",
                }
                urlopen(Request(f"{base_url}/__virtual/inject", data=json.dumps(dc_msg).encode(), headers={"Content-Type": "application/json"}, method="POST")).read()
                for _ in range(40):
                    posted = json.loads(urlopen(f"{base_url}/__virtual/state").read())["postedMessages"]
                    if len(posted) >= 3:
                        break
                    time.sleep(0.1)
                self.assertEqual(len(posted), 3)
                self.assertIn("badhiya", posted[2]["content"].lower())

            finally:
                if java_proc is not None and java_proc.poll() is None:
                    java_proc.kill()
                    java_proc.wait(timeout=5)
                try:
                    os.killpg(os.getpgid(srv_proc.pid), signal.SIGKILL)
                except ProcessLookupError:
                    pass
                srv_proc.wait(timeout=5)

    def test_compiled_linux_elf_binaries_launch_cleanly(self) -> None:
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"):
            self.skipTest("No GUI display available")
        with tempfile.TemporaryDirectory(prefix="xyran-elf-") as td:
            for exe_name in ("Xyran-Setup-linux-x64",):
                exe = ROOT / "dist" / exe_name
                self.assertTrue(exe.is_file(), f"Missing compiled binary: {exe}")
                log_file = Path(td) / f"{exe_name}.log"
                with log_file.open("wb") as lf:
                    proc = subprocess.Popen(
                        [str(exe)],
                        stdout=lf,
                        stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL,
                        start_new_session=True,
                    )
                    try:
                        time.sleep(2.5)
                        self.assertIsNone(
                            proc.poll(),
                            f"{exe_name} exited prematurely ({proc.returncode}): {log_file.read_text(errors='ignore')}",
                        )
                    finally:
                        try:
                            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                        except ProcessLookupError:
                            pass
                        proc.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
