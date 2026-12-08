export interface Industry {
  slug: string;
  /** the value saved on an enquiry (backend services_crm INDUSTRIES) */
  code: string;
  name: string;
  summary: string;
  processes: { task: string; automated: string }[];
  flow: string[];
  services: string[];
}

export const INDUSTRIES: Industry[] = [
  {
    slug: "accounting-firms",
    code: "accounting",
    name: "Accounting and bookkeeping firms",
    summary: "Client data arrives in every shape. Spend the time on review, not entry.",
    processes: [
      { task: "Typing client bills and bank entries", automated: "Documents read and checked, doubtful ones queued for review" },
      { task: "Chasing clients for documents", automated: "Scheduled reminders with a checklist per client" },
      { task: "Rebuilding monthly client reports", automated: "One template refreshed from each client's data" },
    ],
    flow: ["Client sends files", "Read and validated", "Reviewed by staff", "Monthly report"],
    services: ["ai-document-processing", "excel-reporting-automation", "workflow-automation"],
  },
  {
    slug: "recruitment",
    code: "recruitment",
    name: "Recruitment agencies",
    summary: "Less time sorting CVs and scheduling, more time with candidates and clients.",
    processes: [
      { task: "Sorting applications from email and portals", automated: "Applications collected, de-duplicated and tagged by role" },
      { task: "Arranging interviews", automated: "Slot requests and reminders sent automatically" },
      { task: "Weekly client status updates", automated: "Pipeline report generated per client" },
    ],
    flow: ["Application received", "Parsed and tagged", "Shortlist reviewed", "Interview scheduled"],
    services: ["crm-lead-automation", "ai-document-processing", "custom-ai-assistants"],
  },
  {
    slug: "real-estate",
    code: "real_estate",
    name: "Real estate businesses",
    summary: "Answer enquiries while they are warm and keep every site visit on track.",
    processes: [
      { task: "Copying portal enquiries into a sheet", automated: "Enquiries captured into one pipeline" },
      { task: "Remembering follow-ups and site visits", automated: "Reminders to the assigned person" },
      { task: "Preparing booking documents", automated: "Documents filled from the deal record" },
    ],
    flow: ["Portal or website enquiry", "Assigned to an agent", "Visit scheduled", "Booking recorded"],
    services: ["crm-lead-automation", "ai-chatbots", "workflow-automation"],
  },
  {
    slug: "ecommerce",
    code: "ecommerce",
    name: "E-commerce companies",
    summary: "Orders, returns and settlements reconciled without a weekend of spreadsheets.",
    processes: [
      { task: "Reconciling marketplace settlements", automated: "Orders matched to payouts, differences listed" },
      { task: "Answering where-is-my-order messages", automated: "Chatbot reads status from your system" },
      { task: "Combining sales across channels", automated: "One dashboard across channels" },
    ],
    flow: ["Order data collected", "Matched to payments", "Differences flagged", "Dashboard updated"],
    services: ["excel-reporting-automation", "ai-chatbots", "power-bi-dashboards"],
  },
  {
    slug: "small-business",
    code: "sme",
    name: "Small and medium enterprises",
    summary: "Start with the one process that costs you the most hours.",
    processes: [
      { task: "Entering purchases and expenses", automated: "Bills read and recorded with checks" },
      { task: "Chasing customer payments", automated: "Due list and reminders" },
      { task: "Working out the month's position", automated: "Daily and monthly summary" },
    ],
    flow: ["Bill or sale recorded", "Dues tracked", "Reminder sent", "Summary delivered"],
    services: ["workflow-automation", "excel-reporting-automation", "ai-document-processing"],
  },
  {
    slug: "manufacturing",
    code: "manufacturing",
    name: "Manufacturing companies",
    summary: "See stock, orders and production without waiting for someone to compile them.",
    processes: [
      { task: "Compiling daily production sheets", automated: "Shift entries collected into one report" },
      { task: "Purchase requisitions on paper or chat", automated: "Approval workflow with limits" },
      { task: "Checking stock before promising a date", automated: "Stock and order dashboard" },
    ],
    flow: ["Shop-floor entry", "Validated", "Stock updated", "Dashboard"],
    services: ["power-bi-dashboards", "workflow-automation", "end-to-end-automation"],
  },
  {
    slug: "education",
    code: "education",
    name: "Educational institutions",
    summary: "Admissions, fees and notices handled consistently, even in peak season.",
    processes: [
      { task: "Answering the same admission questions", automated: "Chatbot answers from approved information" },
      { task: "Tracking application documents", automated: "Checklist per applicant with reminders" },
      { task: "Following up unpaid fees", automated: "Due list and scheduled reminders" },
    ],
    flow: ["Enquiry", "Application and documents", "Verification", "Fee follow-up"],
    services: ["ai-chatbots", "crm-lead-automation", "workflow-automation"],
  },
  {
    slug: "it-consulting",
    code: "it_consulting",
    name: "IT and consulting companies",
    summary: "Proposals, timesheets and knowledge that do not live in one person's laptop.",
    processes: [
      { task: "Writing proposals from scratch", automated: "Drafts assembled from approved sections" },
      { task: "Collecting timesheets for billing", automated: "Reminders and a billing-ready report" },
      { task: "Searching for past project answers", automated: "Private assistant over your documents" },
    ],
    flow: ["Opportunity logged", "Proposal drafted", "Project tracked", "Billed"],
    services: ["custom-ai-assistants", "crm-lead-automation", "power-bi-dashboards"],
  },
];

export const findIndustry = (slug: string) => INDUSTRIES.find((i) => i.slug === slug);
