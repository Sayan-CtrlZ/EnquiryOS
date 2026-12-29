export const SITE_URL = "https://quoteknit.sayanbuilds.me";
export const SITE_NAME = "QuoteKnit";
export const SITE_ALTERNATE_NAME = "EnquiryOS";
export const REPO_URL = "https://github.com/Sayan-CtrlZ/QuoteKnit";
export const OG_IMAGE_URL = `${SITE_URL}/og-image.png`;

export const DEFAULT_TITLE = "QuoteKnit — B2B Enquiry & Quote Operations Software";
export const DEFAULT_DESCRIPTION =
  "QuoteKnit turns buyer enquiries from Gmail, WhatsApp, web chat, and voice notes into verified, human-approved quotes backed by your catalog and policies.";
export const INDEX_ROBOTS =
  "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1";
export const NOINDEX_ROBOTS = "noindex, nofollow";

export const FAQ_ITEMS = [
  {
    id: "channels",
    question: "Do buyers have to change how they message us?",
    answer:
      "No. Customers keep using Gmail, WhatsApp, web chat, or voice notes. Everything arrives in one unified inbox for your team.",
  },
  {
    id: "pricing",
    question: "Can QuoteKnit ever invent prices or stock numbers?",
    answer:
      "Never. Every unit price and stock count comes directly from your approved product catalog and rate sheets. Missing details are flagged for review.",
  },
  {
    id: "missing",
    question: "What happens if an enquiry is missing sizes or specs?",
    answer:
      "QuoteKnit highlights the missing details and drafts a short clarification question your team can copy or send back to the buyer.",
  },
  {
    id: "approval",
    question: "Can a quote be sent without human approval?",
    answer:
      "No. Every quote requires an approver to sign off on the exact revision before any message leaves your workspace.",
  },
  {
    id: "mobile",
    question: "Does it work on mobile?",
    answer:
      "Yes. Your team can check the inbox, review pipeline stages, and approve quotes cleanly from both desktop and mobile browsers.",
  },
] as const;

export interface PageSeoOptions {
  title: string;
  description?: string;
  canonicalPath?: string;
  robots?: string;
}

function setMetaContent(name: string, content: string): void {
  let tag = document.querySelector<HTMLMetaElement>(`meta[name="${name}"]`);
  if (!tag) {
    tag = document.createElement("meta");
    tag.setAttribute("name", name);
    document.head.appendChild(tag);
  }
  tag.setAttribute("content", content);
}

function setCanonicalHref(href: string): void {
  let link = document.querySelector<HTMLLinkElement>('link[rel="canonical"]');
  if (!link) {
    link = document.createElement("link");
    link.setAttribute("rel", "canonical");
    document.head.appendChild(link);
  }
  link.setAttribute("href", href);
}

export function updatePageSeo({
  title,
  description = DEFAULT_DESCRIPTION,
  canonicalPath = "/",
  robots = INDEX_ROBOTS,
}: PageSeoOptions): void {
  if (typeof document === "undefined") return;
  document.title = title;
  setMetaContent("description", description);
  setMetaContent("robots", robots);
  setMetaContent("googlebot", robots);
  const normalizedPath = canonicalPath.startsWith("/")
    ? canonicalPath
    : `/${canonicalPath}`;
  setCanonicalHref(`${SITE_URL}${normalizedPath}`);
}
