import { useEffect, useState } from "react";
import QRCode from "qrcode";
import { copyText } from "./Card";
import { api } from "../lib/api";

let base: Promise<string> | null = null;
/** On a laptop the page may be open as "localhost", which a phone cannot reach. The server knows its address in the network. */
export const joinUrl = (code: string, page = "d") => {
  const here = location.origin, local = /^(localhost|127\.|\[::1\])/.test(location.hostname);
  if (!local) return Promise.resolve(`${here}/${page}/${code}`);
  base ??= api.demo().then((d) => d.baseUrl || here, () => here);
  return base.then((b) => `${b.replace(/\/$/, "")}/${page}/${code}`);
};

export function Qr({ url, label = "Scan to join" }: { url: string; label?: string }) {
  const [svg, setSvg] = useState("");
  useEffect(() => { let live = true; void QRCode.toString(url, { type: "svg", margin: 2, errorCorrectionLevel: "M", color: { dark: "#16201B", light: "#F1F5EE" } }).then((s) => live && setSvg(s)); return () => { live = false; }; }, [url]);
  return <div className="qr" role="img" aria-label={`${label}: ${url}`} dangerouslySetInnerHTML={{ __html: svg }} />;
}

export function Invitation({ code, words, qr = true }: { code: string; words: string; qr?: boolean }) {
  const [url, setUrl] = useState(`${location.origin}/d/${code}`), [said, setSaid] = useState("");
  useEffect(() => { void joinUrl(code).then(setUrl); }, [code]);
  const share = async () => {
    if (navigator.share) { try { await navigator.share({ text: words, url }); return; } catch (e) { if (e instanceof DOMException && e.name === "AbortError") return; } }
    setSaid((await copyText(`${words} ${url}`)) ? "Link copied." : "Copying is blocked. Read out the code.");
  };
  return (
    <div className="invitation">
      {qr && <Qr url={url} />}
      <p className="code" aria-label={`Code ${code.split("").join(" ")}`}>{code}</p>
      <p className="tiny url">{url}</p>
      <button type="button" className="btn wide" onClick={share}>Send the link</button>
      <p role="status" className="quiet small">{said}</p>
    </div>
  );
}
