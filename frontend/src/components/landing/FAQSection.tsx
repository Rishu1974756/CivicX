import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { useRevealOnScroll } from "../../hooks/useRevealOnScroll";

interface FAQItem {
  id: string;
  question: string;
  answer: string;
}

const FAQ_ITEMS: readonly FAQItem[] = [
  {
    id: "what-is-civicx",
    question: "What is CivicX?",
    answer:
      "CivicX is an AI-powered citizen-to-authority grievance platform built around one principle: don't fill a complaint—just show the problem. Upload or capture a photo and CivicX handles issue detection, GPS capture, authority matching, and official complaint drafting.",
  },
  {
    id: "how-to-report",
    question: "How do I report a civic problem?",
    answer:
      "Create a citizen account, open Report Problem, allow GPS capture (or enter coordinates if needed), and capture or upload a clear photo. CivicX previews the detected issue, resolved authority, and formal complaint so you can review and confirm before submission.",
  },
  {
    id: "know-authority",
    question: "Do I need to know which authority is responsible?",
    answer:
      "No. CivicX uses its verified Authority Resolver to match your detected civic sector and GPS city/state against registered integrations—such as Swachhata (MoHUA), AP CDMA / Puraseva, and CPGRAMS.",
  },
  {
    id: "track-resolution",
    question: "Can I track whether my complaint is resolved?",
    answer:
      "Yes, whenever the selected authority provides live API status retrieval (such as Swachhata). For portal-handoff authorities without a tracking API, CivicX preserves your prepared grievance package and clearly marks status synchronization as unavailable or awaiting citizen action.",
  },
  {
    id: "no-api-authority",
    question: "What happens if an authority does not provide an API?",
    answer:
      "CivicX never fakes an API submission. Instead, it prepares a structured, official complaint draft grounded in RAG documentation, saves your photo evidence URL and location, and guides you smoothly through official portal handoff.",
  },
  {
    id: "email-complaints",
    question: "Can CivicX send complaints through email?",
    answer:
      "Email-based routing is planned only for civic authorities that officially accept grievance reports via verified email addresses. Note that sending an email does not necessarily mean an official government complaint has been registered or assigned a ticket ID.",
  },
  {
    id: "official-government-app",
    question: "Is CivicX an official government application?",
    answer:
      "No. CivicX is an independent civic-tech platform designed to make grievance reporting clearer and faster for citizens. It integrates with authorized APIs when configured and assists citizens in reaching official government portals.",
  },
  {
    id: "uploaded-photo",
    question: "What happens to my uploaded photograph?",
    answer:
      "Your image is validated for safe file headers (JPEG, PNG, or WEBP), hashed to prevent duplicate submissions, analyzed by Gemini Vision, and uploaded to Cloudinary (when configured) so authorities receive a verifiable evidence link attached to your complaint.",
  },
];

/**
 * Accessible animated accordion answering common citizen questions cleanly.
 */
export function FAQSection() {
  const [openId, setOpenId] = useState<string | null>(FAQ_ITEMS[0].id);
  const { ref, visible } = useRevealOnScroll<HTMLElement>();

  return (
    <section
      ref={ref}
      id="faq"
      className={`border-t border-[#E2E8F0] bg-[#F8FAFC] py-16 sm:py-20 transition-transform duration-500 ${
        visible ? "translate-y-0" : "translate-y-2"
      }`}
    >
      <div className="mx-auto max-w-4xl px-4 sm:px-6 space-y-10">
        <div className="text-center space-y-2">
          <p className="text-xs font-bold uppercase tracking-[0.14em] text-[#2563EB]">FAQ</p>
          <h2 className="text-3xl font-extrabold tracking-tight text-[#0F172A] sm:text-4xl">
            Frequently Asked Questions
          </h2>
          <p className="text-sm text-[#64748B]">
            Clear answers about reporting, official portal integrations, email handling, and photo privacy.
          </p>
        </div>

        <div className="space-y-3">
          {FAQ_ITEMS.map((item) => {
            const isOpen = openId === item.id;
            const panelId = `faq-panel-${item.id}`;
            return (
              <div
                key={item.id}
                className="overflow-hidden rounded-2xl border border-[#E2E8F0] bg-white transition-colors"
              >
                <button
                  type="button"
                  aria-expanded={isOpen}
                  aria-controls={panelId}
                  onClick={() => setOpenId(isOpen ? null : item.id)}
                  className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left focus:outline-none focus:ring-2 focus:ring-inset focus:ring-[#2563EB]/40"
                >
                  <span className="text-sm font-bold text-[#0F172A] sm:text-base">{item.question}</span>
                  <ChevronDown
                    className={`h-4 w-4 shrink-0 text-[#64748B] transition-transform duration-200 ${
                      isOpen ? "rotate-180 text-[#2563EB]" : ""
                    }`}
                    aria-hidden="true"
                  />
                </button>

                <div
                  id={panelId}
                  className={`grid transition-all duration-200 ease-out ${
                    isOpen ? "grid-rows-[1fr] opacity-100" : "grid-rows-[0fr] opacity-0"
                  }`}
                >
                  <div className="overflow-hidden">
                    <p className="border-t border-[#E2E8F0]/70 px-5 py-4 text-sm leading-relaxed text-[#64748B]">
                      {item.answer}
                    </p>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
