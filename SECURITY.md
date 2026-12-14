# Security scope

The personal deployment and general-purpose assistant are out of scope. Never reuse host Wrangler credentials, AI keys, bot tokens, private configs or histories. Test using isolated profiles and mock external services. The generated origin must match the installation ID. Only the Paper server receives the relay token and bridge/vision signing keys. Each client receives a short-lived player grant. Monitoring uses a separate read-only key. Treat exported server folders, pairing receipts and local backups as private. Use KNOWN_LIMITATIONS.md for the unfinished release gates.
