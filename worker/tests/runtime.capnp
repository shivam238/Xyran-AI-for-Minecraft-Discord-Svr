using Workerd = import "/workerd/workerd.capnp";
const config :Workerd.Config = (services = [(name="data",disk=(path=".wrangler/test-data",writable=true)),(name="discordMock",worker=(
 compatibilityDate="2026-06-01",
 modules=[(name="discord.js",esModule=embed "discord.js")]
)),(name="pilot",worker=(
 globalOutbound="discordMock",
 compatibilityDate="2026-06-01",
 modules=[(name="main.js",esModule=embed "../.wrangler/runtime.js")],
 bindings=[(name="SMP",durableObjectNamespace="Probe")],
 durableObjectNamespaces=[(className="Probe",uniqueKey="pilot",enableSql=true)],
 durableObjectStorage=(localDisk="data")
))]);
