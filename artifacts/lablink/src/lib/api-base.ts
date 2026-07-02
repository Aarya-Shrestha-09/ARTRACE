const base = import.meta.env.BASE_URL ?? "/";
export const apiBase = base.replace(/\/$/, "").replace(/^\/lablink/, "");
