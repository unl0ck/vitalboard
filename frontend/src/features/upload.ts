import type { Schemas } from "@/api/client";

/** fetch kennt keinen Fortschritt beim Senden, XMLHttpRequest schon. */
export function upload(file: File, progress: (share: number) => void) {
  return new Promise<Schemas["ImportOut"]>((resolve, reject) => {
    const request = new XMLHttpRequest();
    request.open("PUT", `/api/imports?filename=${encodeURIComponent(file.name.slice(0, 255))}`);
    request.setRequestHeader("Content-Type", "application/octet-stream");
    request.upload.onprogress = (event) => progress(event.loaded / Math.max(event.total, 1));
    request.onerror = () => reject(new Error("Die Verbindung ist abgebrochen."));
    request.onload = () => {
      let body: { detail?: unknown } = {};
      try {
        body = JSON.parse(request.responseText);
      } catch {
        // Ein Proxy antwortet bei zu großen Dateien mit HTML.
      }
      if (request.status === 202) resolve(body as Schemas["ImportOut"]);
      else {
        const detail = typeof body.detail === "string" ? body.detail : null;
        reject(new Error(detail ?? `Das Hochladen hat nicht geklappt (${request.status}).`));
      }
    };
    request.send(file);
  });
}
