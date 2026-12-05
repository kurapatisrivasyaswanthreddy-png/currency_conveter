// SVG flags from the `country-flag-icons` package (MIT). Only file URLs are bundled;
// each flag image is downloaded by the browser when it is first shown.
const FLAG_URLS = import.meta.glob<string>("/node_modules/country-flag-icons/3x2/*.svg", {
  query: "?url",
  import: "default",
  eager: true,
});

const byCode: Record<string, string> = {};
for (const [path, url] of Object.entries(FLAG_URLS)) {
  const code = path.split("/").pop()!.replace(".svg", "");
  byCode[code] = url;
}

interface Props {
  code: string; // ISO 3166-1 alpha-2, e.g. "IN"
  className?: string;
}

export function Flag({ code, className = "h-4 w-6" }: Props) {
  const url = byCode[code.toUpperCase()];
  if (!url) {
    return (
      <span className={`inline-grid place-items-center rounded-sm bg-slate-200 text-[9px] font-semibold text-slate-600 ${className}`} aria-hidden>
        {code}
      </span>
    );
  }
  return <img src={url} alt="" aria-hidden className={`shrink-0 rounded-sm object-cover ring-1 ring-black/10 ${className}`} loading="lazy" />;
}
