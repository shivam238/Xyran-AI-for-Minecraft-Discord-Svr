globalThis.fetch = async () => { throw Error("External fetch disabled in chat tests"); };
globalThis.WebSocket = class { constructor() { throw Error("External WebSocket disabled in chat tests"); } };
