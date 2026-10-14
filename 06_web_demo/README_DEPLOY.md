# Publicar el demo (gratis, estático)

El demo es **100% estático** (HTML + WebAssembly, sin servidor). Carpeta a publicar:
**`public/`** — contiene `index.html`, `queens_complete.js`, `queens_complete.wasm`.

> ⚠️ Importante: el archivo `.wasm` debe servirse por **HTTP**, no abrir con doble clic
> (`file://` no carga WebAssembly). Por eso se prueba con un servidor local y se sube a un host.

---

## 1) Probar en tu PC (local)

En la carpeta `public/`:
```bash
python -m http.server 8777
```
Abre en el navegador: http://localhost:8777/
(o usa `serve_local.bat` con doble clic)

---

## 2) Publicar GRATIS — opción A: Cloudflare Pages (recomendado)

1. Entra a https://pages.cloudflare.com (cuenta gratis).
2. "Create a project" → "Direct Upload" (no necesitas Git).
3. Arrastra la carpeta **`public/`** completa.
4. Queda en `https://<tu-proyecto>.pages.dev` — listo, con HTTPS y rápido en todo el mundo.
Costo: **$0**. Sirve `.wasm` con el MIME correcto automáticamente.

## 2) Publicar GRATIS — opción B: GitHub Pages

1. Crea un repo (puede ser privado→público) y sube el contenido de `public/` a la raíz
   (o a `/docs`).
2. Repo → Settings → Pages → Source: la rama y carpeta donde subiste.
3. Queda en `https://<usuario>.github.io/<repo>/`.
Costo: **$0**.

## 2) Publicar GRATIS — opción C: Netlify

Arrastra `public/` en https://app.netlify.com/drop → URL instantánea `*.netlify.app`.

---

## 3) Dominio propio (opcional, ~$10/año)

No hace falta para lanzar (usa el subdominio gratis). Si el video pega:
- **Cloudflare Registrar** (precio de costo, sin markup) o **Namecheap**.
- En Cloudflare Pages: "Custom domains" → agregar tu dominio → sigue las instrucciones DNS.

**Recomendación:** lanza con el subdominio gratis (`*.pages.dev`). Compra dominio solo
cuando tengas tracción. Mínimo costo, cero fricción.

---

## Notas técnicas
- No usa threads ni SharedArrayBuffer → no requiere headers COOP/COEP especiales.
- Tamaño total: ~38 KB (el `.wasm` son 11.5 KB). Carga instantánea.
- Límite del solver: N ≤ 4096 (constante `MAXN` en `queens_complete.c`; recompilar para más).
