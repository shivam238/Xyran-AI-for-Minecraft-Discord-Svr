CREATE TABLE IF NOT EXISTS memories(
  actor TEXT NOT NULL, topic TEXT NOT NULL, quote TEXT NOT NULL, ts INTEGER NOT NULL,
  PRIMARY KEY(actor, topic), UNIQUE(actor, quote)
);
CREATE INDEX IF NOT EXISTS memory_expiry ON memories(ts);
CREATE INDEX IF NOT EXISTS speaker_history ON history(actor,ts);
