const ICONS = {
  activity: (
    <path d="M3 12h4l2.25-7 4.5 14L16 12h5" />
  ),
  archive: (
    <>
      <path d="M4 7.5h16v12H4z" />
      <path d="M3 4.5h18v3H3zM9 11h6" />
    </>
  ),
  back: (
    <>
      <path d="m11 7-5 5 5 5" />
      <path d="M18 7.5v9M7 12h11" />
    </>
  ),
  clear: (
    <>
      <path d="M4 7h16M9 7V4h6v3M7 7l1 13h8l1-13" />
      <path d="M10 11v5M14 11v5" />
    </>
  ),
  close: <path d="m6 6 12 12M18 6 6 18" />,
  forward: (
    <>
      <path d="m13 7 5 5-5 5" />
      <path d="M6 7.5v9M17 12H6" />
    </>
  ),
  grid: (
    <>
      <path d="M4 4h16v16H4zM4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16" />
    </>
  ),
  info: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M12 10.5v6M12 7.5h.01" />
    </>
  ),
  maximize: (
    <path d="M9 4H4v5M15 4h5v5M20 15v5h-5M9 20H4v-5" />
  ),
  minimize: (
    <path d="M9 4v5H4M15 4v5h5M20 15h-5v5M4 15h5v5" />
  ),
  pause: <path d="M8.5 5v14M15.5 5v14" />,
  sound: <path d="M3 9h4l5-4v14l-5-4H3zM15.5 8a6 6 0 0 1 0 8M18 5a10 10 0 0 1 0 14" />,
  muted: <path d="M3 9h4l5-4v14l-5-4H3zM16 9l5 6m0-6-5 6" />,
  peak: (
    <>
      <path d="M3 16h4l2.2-8 3.2 11 2.4-7H21" />
      <path d="M12 4v4" opacity="0.55" />
    </>
  ),
  play: <path d="m8 5 11 7-11 7Z" />,
  refresh: (
    <>
      <path d="M20 7v5h-5M4 17v-5h5" />
      <path d="M18.5 9a7.5 7.5 0 0 0-13-2M5.5 15a7.5 7.5 0 0 0 13 2" />
    </>
  ),
  moon: (
    <path d="M20.2 15.1A8.4 8.4 0 0 1 8.9 3.8 8.5 8.5 0 1 0 20.2 15Z" />
  ),
  sun: (
    <>
      <circle cx="12" cy="12" r="3.5" />
      <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
    </>
  ),
  upload: (
    <>
      <path d="M12 16V4M7.5 8.5 12 4l4.5 4.5" />
      <path d="M5 15v5h14v-5" />
    </>
  )
};

export function Icon({ name, size = 20 }) {
  const content = ICONS[name];

  if (!content) {
    return null;
  }

  return (
    <svg
      aria-hidden="true"
      className="icon"
      fill="none"
      focusable="false"
      height={size}
      stroke="currentColor"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth="1.75"
      viewBox="0 0 24 24"
      width={size}
    >
      {content}
    </svg>
  );
}
