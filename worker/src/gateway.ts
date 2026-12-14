type Session = { session_id: string; resume_gateway_url: string; seq: number };
type State = {
  session?: Session;
  retry: number;
  failures: number;
  fatal?: number;
  identifies: number[];
  opens: number;
};
export interface Store {
  get<T>(key: string, fallback: T): T;
  set(key: string, value: unknown): void;
}
export class Gateway {
  state: State;
  socket?: WebSocket;
  connecting = false;
  ready = false;
  waiting = false;
  deadline = 0;
  loginTimer?: number;
  timer?: number;
  retryTimer?: number;
  constructor(
    private db: Store,
    private token: string,
    private id: string,
    private receive: (data: unknown) => void,
  ) {
    this.state = db.get("gateway", {
      retry: 0,
      failures: 0,
      identifies: [],
      opens: 0,
    });
  }
  save() {
    this.db.set("gateway", this.state);
  }
  async check() {
    if (this.state.fatal || this.connecting) return;
    if (this.socket) {
      if (Date.now() > this.deadline) this.drop();
      return;
    }
    if (Date.now() < this.state.retry) return;
    this.connecting = true;
    try {
      const base =
        this.state.session?.resume_gateway_url ?? "wss://gateway.discord.gg";
      if (!/^wss:\/\/gateway(?:-[a-z0-9-]+)?\.discord\.gg\/?$/.test(base)) {
        delete this.state.session;
        throw Error();
      }
      const url = new URL(base.replace("wss:", "https:"));
      url.search = "?v=10&encoding=json";
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 12000);
      const r = await fetch(url, {
        headers: { Upgrade: "websocket" },
        redirect: "manual",
        signal: controller.signal,
      }).finally(() => clearTimeout(timeout));
      const ws = r.webSocket;
      if (!ws) {
        this.drop(0, Number(r.headers.get("Retry-After")) * 1000);
        return;
      }
      this.socket = ws;
      this.deadline = Date.now() + 20000;
      ws.addEventListener("message", (e) => {
        if (this.socket !== ws) return;
        try {
          this.frame(JSON.parse(String(e.data)));
        } catch {
          this.drop();
        }
      });
      ws.addEventListener("close", (e) => {
        if (this.socket === ws) this.drop(e.code);
      });
      ws.addEventListener("error", () => {
        if (this.socket === ws) this.drop();
      });
      ws.accept();
      this.loginTimer = setTimeout(() => {
        if (this.socket === ws && !this.ready) this.drop();
      }, 45000);
    } catch {
      this.drop();
    } finally {
      this.connecting = false;
    }
  }
  drop(code = 0, delay = 0) {
    const old = this.socket;
    this.socket = undefined;
    this.ready = this.waiting = false;
    clearTimeout(this.loginTimer ?? null);
    clearTimeout(this.timer ?? null);
    clearTimeout(this.retryTimer ?? null);
    try {
      old?.close(4000, "reconnecting");
    } catch {
      /* already closed */
    }
    const s = this.state;
    if ([4007, 4009].includes(code)) delete s.session;
    if ([4004, 4010, 4011, 4012, 4013, 4014].includes(code)) s.fatal = code;
    const ms = Math.max(
      delay || 0,
      code === 4008 ? 60000 : 6000,
      Math.min(300000, 2000 * 2 ** Math.min(8, s.failures++)) *
        (1 + Math.random() / 2),
    );
    s.retry = Date.now() + ms;
    this.save();
    if (!s.fatal)
      this.retryTimer = setTimeout(() => void this.check(), Math.ceil(ms));
  }
  send(op: number, d: unknown) {
    this.socket!.send(JSON.stringify({ op, d }));
  }
  beat(interval: number) {
    if (this.waiting) return this.drop();
    try {
      this.send(1, this.state.session?.seq ?? null);
    } catch {
      return this.drop();
    }
    this.waiting = true;
    this.deadline = Date.now() + interval + 5000;
    this.timer = setTimeout(() => this.beat(interval), interval);
  }
  frame({ op, t, d, s }: { op: number; t?: string; d: unknown; s?: number }) {
    const st = this.state;
    switch (op) {
      case 10: {
        const interval = Number(
          (d as { heartbeat_interval: number }).heartbeat_interval,
        );
        if (!Number.isFinite(interval) || interval < 1000 || interval > 120000)
          return this.drop();
        this.deadline = Date.now() + interval + 5000;
        this.timer = setTimeout(
          () => this.beat(interval),
          Math.random() * interval,
        );
        if (st.session)
          this.send(6, {
            token: this.token,
            session_id: st.session.session_id,
            seq: st.session.seq,
          });
        else {
          const now = Date.now();
          st.identifies = st.identifies.filter((x) => x > now - 86400000);
          if (st.identifies.length >= 100)
            return this.drop(0, st.identifies[0] + 86400000 - now);
          if (now - (st.identifies.at(-1) ?? 0) < 5500) return this.drop();
          st.identifies.push(now);
          this.save();
          this.send(2, {
            token: this.token,
            intents: 33281,
            properties: { os: "linux", browser: "xyran", device: "xyran" },
          });
        }
        break;
      }
      case 1:
        this.send(1, st.session?.seq ?? null);
        this.waiting = true;
        break;
      case 11:
        this.waiting = false;
        break;
      case 7:
        this.drop();
        break;
      case 9:
        if (d !== true) delete st.session;
        this.drop();
        break;
      case 0: {
        if (typeof s !== "number") return;
        if (t === "READY") {
          const r = d as Session & { user: { id: string } };
          if (r.user.id !== this.id) return this.drop(4004);
          st.session = {
            session_id: r.session_id,
            resume_gateway_url: r.resume_gateway_url,
            seq: s,
          };
        }
        if (!st.session) return;
        if (t === "READY" || t === "RESUMED") {
          this.ready = true;
          st.opens++;
          st.failures = 0;
          st.retry = 0;
        }
        if (t === "MESSAGE_CREATE") this.receive(d);
        st.session.seq = s;
        this.save();
      }
    }
  }
}
