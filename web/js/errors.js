// Shared error helpers for future modular web UI
export function safeUiError(msg){ try{ console.warn("[ElfRanr]", msg); }catch(e){} }
