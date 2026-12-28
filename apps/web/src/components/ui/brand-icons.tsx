import type { SVGProps } from "react";

type IconProps = SVGProps<SVGSVGElement>;

/** Official multi-color Gmail mark (vector, zero external requests). */
export function GmailColorIcon({ className = "size-4", ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" {...props}>
      <path
        fill="#4285F4"
        d="M22 6.8v11.4c0 .99-.81 1.8-1.8 1.8H18V10.6L12 15l-6-4.4V20H3.8C2.81 20 2 19.19 2 18.2V6.8c0-1.45 1.65-2.29 2.82-1.42L6 6.26 12 10.7l6-4.44 1.18-.88C20.35 4.51 22 5.35 22 6.8Z"
      />
      <path fill="#34A853" d="M18 10.6V20h2.2c.99 0 1.8-.81 1.8-1.8V6.8L18 10.6Z" />
      <path fill="#FBBC05" d="M18 6.26V10.6L22 6.8c0-1.45-1.65-2.29-2.82-1.42L18 6.26Z" />
      <path fill="#EA4335" d="M6 10.6V6.26L12 10.7l6-4.44V10.6L12 15l-6-4.4Z" />
      <path fill="#C5221F" d="M2 6.8c0-1.45 1.65-2.29 2.82-1.42L6 6.26V10.6L2 6.8Z" />
    </svg>
  );
}

/** Official green WhatsApp speech-bubble phone mark. */
export function WhatsAppColorIcon({ className = "size-4", ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" {...props}>
      <path
        fill="#25D366"
        d="M12.04 2C6.52 2 2.04 6.48 2.04 12c0 1.76.46 3.48 1.34 5L2 22l5.15-1.35a9.95 9.95 0 0 0 4.89 1.29h.01c5.52 0 10-4.48 10-10S17.56 2 12.04 2Z"
      />
      <path
        fill="#FFFFFF"
        d="M17.52 14.37c-.3-.15-1.76-.87-2.03-.97-.27-.1-.47-.15-.67.15-.2.3-.77.97-.94 1.17-.17.2-.35.22-.64.07-.3-.15-1.26-.46-2.39-1.47-.88-.79-1.48-1.76-1.65-2.06-.17-.3-.02-.46.13-.61.13-.13.3-.35.45-.52.15-.17.2-.3.3-.5.1-.2.05-.37-.02-.52-.08-.15-.67-1.62-.92-2.21-.24-.58-.49-.5-.67-.51h-.57c-.2 0-.52.07-.79.37-.27.3-1.04 1.02-1.04 2.48 0 1.46 1.07 2.88 1.21 3.08.15.2 2.1 3.2 5.08 4.49.71.31 1.26.49 1.69.63.71.23 1.36.2 1.87.12.57-.09 1.76-.72 2.01-1.41.25-.7.25-1.29.17-1.41-.07-.12-.27-.2-.57-.35Z"
      />
    </svg>
  );
}

/** Green Sheets / CSV catalog icon. */
export function SheetsColorIcon({ className = "size-4", ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" {...props}>
      <path
        fill="#0F9D58"
        d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2Z"
      />
      <path fill="#87CEAC" d="M14 2v5h5l-5-5Z" />
      <path
        fill="#FFFFFF"
        d="M7.5 11.5h9v1.6h-9v-1.6Zm0 3h9v1.6h-9v-1.6Zm0 3h9v1.6h-9v-1.6Zm3.6-6h1.6v7.6h-1.6v-7.6Z"
      />
    </svg>
  );
}

/** Red PDF document icon. */
export function PdfColorIcon({ className = "size-4", ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" {...props}>
      <path
        fill="#EA4335"
        d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2Z"
      />
      <path fill="#FCA5A5" d="M14 2v5h5l-5-5Z" />
      <rect x="6.5" y="12.5" width="11" height="5.5" rx="1.2" fill="#FFFFFF" fillOpacity="0.92" />
      <text
        x="12"
        y="16.5"
        textAnchor="middle"
        fill="#B91C1C"
        fontSize="4.6"
        fontWeight="700"
        fontFamily="system-ui, sans-serif"
      >
        PDF
      </text>
    </svg>
  );
}

/** Blue Web Chat icon. */
export function WebChatColorIcon({ className = "size-4", ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" {...props}>
      <path
        fill="#38BDF8"
        d="M4 5.5A3.5 3.5 0 0 1 7.5 2h9A3.5 3.5 0 0 1 20 5.5v7A3.5 3.5 0 0 1 16.5 16H11l-4.5 3.6c-.66.52-1.5.06-1.5-.78V16A3.5 3.5 0 0 1 4 12.5v-7Z"
      />
      <circle cx="8.5" cy="9" r="1.2" fill="#FFFFFF" />
      <circle cx="12" cy="9" r="1.2" fill="#FFFFFF" />
      <circle cx="15.5" cy="9" r="1.2" fill="#FFFFFF" />
    </svg>
  );
}

/** Violet Voice Notes icon. */
export function VoiceColorIcon({ className = "size-4", ...props }: IconProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true" {...props}>
      <rect x="2" y="2" width="20" height="20" rx="6" fill="#8B5CF6" />
      <rect x="6.5" y="10" width="2" height="4" rx="1" fill="#FFFFFF" />
      <rect x="10.2" y="6.5" width="2" height="11" rx="1" fill="#FFFFFF" />
      <rect x="13.8" y="8.5" width="2" height="7" rx="1" fill="#FFFFFF" />
      <rect x="17.2" y="10.5" width="1.6" height="3" rx="0.8" fill="#FFFFFF" />
    </svg>
  );
}
