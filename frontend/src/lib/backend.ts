export function backendUrl(path: string) {
  const url = new URL(process.env.PS7_BACKEND_URL ?? "http://127.0.0.1:9000");
  url.pathname = path;
  return url;
}
