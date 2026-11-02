import { useId } from "react";

/**
 * Marca original de ECG Research Monitor.
 *
 * Complejo PQRST estilizado (onda P suave, QRS afilado, onda T ancha) con el
 * pico R destacado: el intervalo R-R es el nucleo del analisis de arritmias
 * de este proyecto. Mismo trazado que favicon.svg y docs/brand/ para mantener
 * la identidad en todos los soportes.
 *
 * Variantes:
 * - "tile" (por defecto): azulejo con cuadricula y degradado. El tema claro
 *   adapta solo la paleta mediante --brand-*; el oscuro conserva el favicon.
 * - "plain": solo trazado + pico. Hereda `currentColor` y `--monitor-peak`,
 *   util donde el fondo lo pone el contenedor.
 */
const PQRST_PATH =
  "M5.5 29h4.7c1.2 0 1.6-3.4 3.2-3.4s2 3.4 3.2 3.4H19l1.2 2.2 2.6-20 2.6 24.4 1.3-6.6h2.7c1.4 0 1.8-4.8 4-4.8s2.6 4.8 4.2 4.8h4.9";

export function BrandMark({ size = 42, title, variant = "tile" }) {
  const uid = useId();
  const bgId = `${uid}-bg`;
  const traceId = `${uid}-trace`;
  const frameId = `${uid}-frame`;

  if (variant === "plain") {
    return (
      <svg
        aria-hidden={title ? undefined : "true"}
        role={title ? "img" : undefined}
        viewBox="0 0 48 48"
        width={size}
        height={size}
        fill="none"
      >
        {title ? <title>{title}</title> : null}
        <g strokeLinecap="round" strokeLinejoin="round">
          <path
            d={PQRST_PATH}
            stroke="currentColor"
            strokeOpacity=".22"
            strokeWidth="5.5"
          />
          <path d={PQRST_PATH} stroke="currentColor" strokeWidth="2.9" />
        </g>
        <circle
          cx="22.8"
          cy="11.2"
          r="4.4"
          fill="var(--monitor-peak, #f0bf5a)"
          fillOpacity=".3"
        />
        <circle
          cx="22.8"
          cy="11.2"
          r="2.2"
          fill="var(--monitor-peak, #f0bf5a)"
        />
      </svg>
    );
  }

  return (
    <svg
      className="brand-mark"
      aria-hidden={title ? undefined : "true"}
      role={title ? "img" : undefined}
      viewBox="0 0 48 48"
      width={size}
      height={size}
      fill="none"
    >
      {title ? <title>{title}</title> : null}
      <defs>
        <linearGradient id={bgId} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="var(--brand-background-start, #0e2028)" />
          <stop offset="1" stopColor="var(--brand-background-end, #050b0e)" />
        </linearGradient>
        <linearGradient id={traceId} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="var(--brand-trace, #54e6a5)" stopOpacity="var(--brand-trace-edge-opacity, .55)" />
          <stop offset=".3" stopColor="var(--brand-trace, #54e6a5)" />
          <stop offset=".75" stopColor="var(--brand-trace-highlight, #7defbd)" />
          <stop offset="1" stopColor="var(--brand-trace, #54e6a5)" stopOpacity="var(--brand-trace-edge-opacity, .55)" />
        </linearGradient>
        <clipPath id={frameId}>
          <rect width="48" height="48" rx="12" />
        </clipPath>
      </defs>
      <rect width="48" height="48" rx="12" fill={`url(#${bgId})`} />
      <g clipPath={`url(#${frameId})`} stroke="var(--brand-trace, #54e6a5)" strokeWidth="1">
        <path
          d="M12 0v48M24 0v48M36 0v48M0 12h48M0 24h48M0 36h48"
          strokeOpacity="var(--brand-grid-opacity, .08)"
        />
      </g>
      <rect
        x=".75"
        y=".75"
        width="46.5"
        height="46.5"
        rx="11.25"
        fill="none"
        stroke="var(--brand-trace, #54e6a5)"
        strokeOpacity="var(--brand-border-opacity, .32)"
        strokeWidth="1.5"
      />
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        <path
          d={PQRST_PATH}
          stroke="var(--brand-trace, #54e6a5)"
          strokeOpacity="var(--brand-halo-opacity, .18)"
          strokeWidth="5.5"
        />
        <path d={PQRST_PATH} stroke={`url(#${traceId})`} strokeWidth="2.9" />
      </g>
      <circle cx="22.8" cy="11.2" r="4.4" fill="var(--brand-peak-halo, #f0bf5a)" fillOpacity="var(--brand-peak-halo-opacity, .28)" />
      <circle cx="22.8" cy="11.2" r="2.2" fill="var(--brand-peak, #f6d488)" />
    </svg>
  );
}
