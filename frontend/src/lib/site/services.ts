// Page text for each automation service. Price, timeline and visibility come from the API (editable in Admin);
// the values here are the fallback. Keep every statement to what we can actually do on a project: integrations
// are built per project, and no results or customers are claimed.

export interface Faq {
  q: string;
  a: string;
}

export interface Service {
  slug: string;
  name: string;
  startingPriceInr: number;
  timeline: string;
  summary: string;
  problems: string[];
  solution: string;
  flow: string[];
  integrations: string[];
  benefits: string[];
  useCases: string[];
  faqs: Faq[];
  demo?: { href: string; label: string };
  /** Concrete jobs, shown as cards on the service page and the home page. */
  examples?: { title: string; body: string }[];
  /** What a first project normally hands over. The quotation is what binds. */
  included?: string[];
}

const COMMON_FAQS: Faq[] = [
  {
    q: "What does the starting price cover?",
    a: "A small, clearly defined first scope. After a discovery call you get a written quotation with the scope, deliverables and what is excluded. Third-party licences and usage fees are billed by their providers.",
  },
  {
    q: "Who owns the accounts and the data?",
    a: "Wherever practical the automation runs on your own accounts and credentials, so your data stays with you and you can take it over.",
  },
];

export const SERVICES: Service[] = [
  {
    slug: "workflow-automation",
    name: "Business Workflow Automation",
    startingPriceInr: 14999,
    timeline: "1-3 weeks",
    summary: "Remove the copying, chasing and reminding that happens between your tools.",
    problems: [
      "The same details are typed into several systems.",
      "Approvals sit in chat threads and are forgotten.",
      "Nobody knows what is waiting on whom.",
    ],
    solution:
      "We map one process end to end, then automate the hand-offs: data moves between tools on its own, approvals have an owner and a due date, and exceptions are flagged for a person.",
    flow: ["Form, email or file arrives", "Checked against your rules", "Sent for approval", "Recorded and notified"],
    integrations: ["n8n", "Microsoft Power Automate", "Google Workspace", "Microsoft 365", "REST APIs and webhooks"],
    benefits: [
      "Less re-typing and fewer copy errors",
      "A visible status for every item",
      "A process that does not depend on one person's memory",
    ],
    useCases: ["Purchase approvals", "New client onboarding", "Leave and expense requests"],
    examples: [
      { title: "Invoice entry", body: "Bills arriving by email are read, checked and queued for your accounts software." },
      { title: "Daily MIS email", body: "Yesterday's sales, collections and stock reach the owner each morning." },
      { title: "Purchase approvals", body: "A request goes to the right person, with reminders until it is decided." },
      { title: "Payment reminders", body: "Customers with overdue bills get a polite reminder you have approved." },
      { title: "Lead follow-up", body: "Each enquiry is logged, assigned and chased before it goes cold." },
      { title: "New joiner checklist", body: "Documents, logins and tasks are requested and tracked in one place." },
    ],
    faqs: [
      {
        q: "Do we have to change the tools we use?",
        a: "Usually not. We connect what you already use, as long as it offers an API, export or webhook.",
      },
      ...COMMON_FAQS,
    ],
  },
  {
    slug: "excel-reporting-automation",
    name: "Excel and Reporting Automation",
    startingPriceInr: 14999,
    timeline: "1-2 weeks",
    summary: "Turn the monthly spreadsheet marathon into a refresh button.",
    problems: [
      "MIS reports are rebuilt by hand every week or month.",
      "Several versions of the same file disagree.",
      "A formula breaks and nobody notices.",
    ],
    solution:
      "We take your raw exports and build a repeatable pipeline that cleans, combines and checks them, then produces the same report every time, with the checks visible.",
    flow: ["Exports collected", "Cleaned and combined", "Totals reconciled", "Report delivered"],
    integrations: ["Excel", "Google Sheets", "CSV exports from accounting and billing software", "PostgreSQL"],
    benefits: ["Reports in minutes, not days", "One version of the numbers", "Mismatches caught before they are sent"],
    useCases: ["Sales and collections MIS", "Branch-wise expense report", "Stock ageing report"],
    faqs: [
      {
        q: "Can the output stay in Excel?",
        a: "Yes. If your team lives in Excel, the result can be an Excel file in your own layout.",
      },
      ...COMMON_FAQS,
    ],
    demo: { href: "/demos/spreadsheet-report", label: "Try the spreadsheet report demo" },
  },
  {
    slug: "ai-document-processing",
    name: "AI Document Processing",
    startingPriceInr: 24999,
    timeline: "2-4 weeks",
    summary: "Read invoices, bills and forms into your system, with a person checking the doubtful ones.",
    problems: [
      "Staff type invoice details by hand.",
      "GSTINs, totals and tax splits are mistyped.",
      "Documents wait days to be entered.",
    ],
    solution:
      "Documents are read with OCR and AI, each field is validated (GSTIN check digit, totals, tax split), and anything uncertain goes to a review screen before it is recorded.",
    flow: ["Document received", "Fields read", "Validated", "Reviewed if unsure", "Posted to your system"],
    integrations: ["Email inboxes", "Google Drive and SharePoint", "OpenAI or Anthropic APIs", "Azure", "REST APIs"],
    benefits: ["Less manual entry", "Errors caught at entry", "A searchable record of each source document"],
    useCases: ["Supplier invoices", "Expense receipts", "KYC and application forms"],
    faqs: [
      {
        q: "Is it always accurate?",
        a: "No system reads every document correctly. We measure accuracy on a sample of your documents during the project and route doubtful ones to a person.",
      },
      ...COMMON_FAQS,
    ],
    demo: { href: "/demos/invoice-reader", label: "Try the invoice reading demo" },
  },
  {
    slug: "power-bi-dashboards",
    name: "Power BI Dashboard Development",
    startingPriceInr: 24999,
    timeline: "2-3 weeks",
    summary: "Dashboards that answer the questions you ask every Monday.",
    problems: [
      "Figures arrive late and need explaining.",
      "Each department reports differently.",
      "Nobody can drill from a total to the transactions behind it.",
    ],
    solution:
      "We agree the measures first, build a clean data model, then design dashboards around decisions: what changed, why, and what needs attention.",
    flow: ["Data sources connected", "Modelled once", "Measures defined", "Dashboards refreshed on schedule"],
    integrations: ["Power BI", "Microsoft Fabric", "Azure SQL and PostgreSQL", "Excel and SharePoint"],
    benefits: ["Definitions everyone shares", "Scheduled refresh", "Drill-down from summary to detail"],
    useCases: ["Sales performance", "Cash flow and receivables", "Production and inventory"],
    examples: [
      { title: "Sales", body: "By month, branch, product and salesperson, against last year or a target." },
      { title: "Money owed", body: "Who owes what, how late it is, and which customers to call first." },
      { title: "Stock", body: "What is running out, what is not moving, and what money is tied up in it." },
      { title: "Expenses", body: "Spend by head and branch against budget, down to the individual entry." },
      { title: "Production", body: "Output, rejection and downtime by line, shift and item." },
      { title: "Owner's summary", body: "One page with the few figures you check every morning." },
    ],
    included: [
      "A list of agreed measures with their definitions",
      "A cleaned data model connected to your sources",
      "The dashboard pages in your own Power BI workspace",
      "Scheduled refresh, where your sources allow it",
      "A walkthrough for the people who will use it",
    ],
    demo: { href: "/demos/power-bi", label: "See a sample dashboard" },
    faqs: [
      {
        q: "Do we need Power BI licences?",
        a: "Sharing reports normally needs Microsoft licences, which you buy from Microsoft. We tell you which before you commit.",
      },
      ...COMMON_FAQS,
    ],
  },
  {
    slug: "ai-chatbots",
    name: "AI Chatbot Development",
    startingPriceInr: 29999,
    timeline: "2-4 weeks",
    summary: "Answer routine customer questions at any hour, and hand over cleanly when it should.",
    problems: [
      "The same questions arrive all day.",
      "Enquiries outside working hours are lost.",
      "Staff are interrupted to look up order or account status.",
    ],
    solution:
      "A chatbot grounded in your own approved content and, where you allow it, your systems. It says when it does not know and passes the conversation to a person.",
    flow: ["Customer asks", "Approved content searched", "Answer with source", "Handover to a person if needed"],
    integrations: ["Website chat", "WhatsApp Business API", "CRM and helpdesk APIs", "OpenAI or Anthropic APIs"],
    benefits: ["Faster first reply", "Fewer repeat questions for staff", "A record of what customers ask"],
    useCases: ["Admissions enquiries", "Order status", "Appointment requests"],
    faqs: [
      {
        q: "Can it run on WhatsApp?",
        a: "Yes, through the WhatsApp Business API. Meta's approval, templates and per-message charges apply.",
      },
      ...COMMON_FAQS,
    ],
  },
  {
    slug: "crm-lead-automation",
    name: "CRM and Lead Automation",
    startingPriceInr: 29999,
    timeline: "2-4 weeks",
    summary: "Every enquiry captured, assigned and followed up.",
    problems: [
      "Leads sit in inboxes and phones.",
      "Follow-ups depend on memory.",
      "You cannot tell which source brings customers.",
    ],
    solution:
      "Enquiries from your forms, email and listings land in one pipeline, are scored by rules you can read, assigned, and chased with reminders.",
    flow: ["Enquiry captured", "Scored and assigned", "Follow-up reminders", "Won or lost recorded"],
    integrations: ["Your CRM's API", "Google Workspace and Microsoft 365", "WhatsApp Business API", "Webhooks"],
    benefits: ["Fewer forgotten enquiries", "A visible pipeline", "Conversion by source"],
    useCases: ["Property enquiries", "Recruitment client leads", "Course admissions"],
    faqs: [
      {
        q: "We have no CRM. Is that a problem?",
        a: "No. We can start with a simple one, or set up a pipeline in tools you already pay for.",
      },
      ...COMMON_FAQS,
    ],
    demo: { href: "/demos/email-triage", label: "Try the email sorting demo" },
  },
  {
    slug: "custom-ai-assistants",
    name: "Custom AI Assistants",
    startingPriceInr: 49999,
    timeline: "4-6 weeks",
    summary: "An assistant that knows your documents and procedures, and shows where an answer came from.",
    problems: [
      "Answers are buried across files and people.",
      "New staff take weeks to find things.",
      "Public AI tools do not know your business, and should not be fed your confidential data.",
    ],
    solution:
      "A private assistant over your documents with access control, citations for each answer, and logging, built on a model and hosting you choose.",
    flow: ["Documents indexed", "Question asked", "Relevant passages found", "Answer with citations"],
    integrations: ["SharePoint and Google Drive", "PostgreSQL", "Azure", "OpenAI or Anthropic APIs"],
    benefits: ["Less time searching", "Consistent answers", "Access follows your permissions"],
    useCases: ["HR policy questions", "Product and service knowledge", "Support team assistant"],
    faqs: [
      {
        q: "Is our data used to train the model?",
        a: "We choose providers and settings that do not train on your data by default, and show you their terms before anything is connected.",
      },
      ...COMMON_FAQS,
    ],
  },
  {
    slug: "ai-agents",
    name: "AI Agents for Business Tasks",
    startingPriceInr: 49999,
    timeline: "3-5 weeks",
    summary: "An AI agent that does one defined job across your tools, with a person approving anything that matters.",
    problems: [
      "Routine jobs that need several steps and some judgement still need a person at every step.",
      "Fixed-rule automations break when the email, invoice or request is worded differently each time.",
      "You want AI to do work, not just answer questions, but not to act without limits.",
    ],
    solution:
      "We build one agent for one clearly defined job. It reads the input, works out the next step using your rules, and uses only the tools and accounts you give it. Before anything hard to undo, such as messaging a customer, paying or deleting, it stops and asks a person. Every action is logged.",
    flow: [
      "Email, form, message or schedule starts it",
      "Agent reads the task and plans the steps",
      "Uses your tools within set limits",
      "A person approves what matters",
      "Result logged and reported",
    ],
    integrations: [
      "n8n",
      "Microsoft Power Automate",
      "Google Workspace",
      "Microsoft 365",
      "REST APIs and webhooks",
      "OpenAI or Anthropic APIs",
    ],
    benefits: [
      "Copes with varied inputs that fixed rules cannot",
      "Limited permissions and a log of every action",
      "A person stays in control of the decisions that matter",
    ],
    useCases: ["Chasing overdue invoices", "Sorting and drafting replies for a shared inbox", "Matching a bank statement to your books"],
    examples: [
      { title: "Invoice chaser", body: "Finds bills past their due date, drafts a reminder for each customer in your tone, and sends only the ones you approve." },
      { title: "Inbox helper", body: "Sorts incoming email by type, drafts replies from your approved answers, and flags what needs you." },
      { title: "Bank matching", body: "Matches statement lines to your records and lists the ones it could not match, with its reason." },
      { title: "Supplier follow-up", body: "Checks open orders against promised dates and drafts a note to each supplier who is late." },
      { title: "Lead notes", body: "Reads each new enquiry's company website and prepares a short note before your first call." },
      { title: "Weekly summary", body: "Pulls figures from your sheets, writes a plain-language summary and sends it to you to review." },
    ],
    included: [
      "One agent for one defined job, described in writing",
      "The tools it may use and what it may never do",
      "Approval steps for sending, paying and deleting",
      "A log of its actions that you can read",
      "A test on your own real examples before it goes live",
      "A short guide for your team",
    ],
    faqs: [
      {
        q: "How is an agent different from a chatbot or a normal automation?",
        a: "A chatbot answers questions. A normal automation follows fixed steps. An agent decides the steps for a task whose input varies, and uses tools to carry them out. Where the job is fixed, we will tell you plain automation is simpler and cheaper.",
      },
      {
        q: "Can it make mistakes?",
        a: "Yes. AI can misread a request or get something wrong. That is why we limit what it can do, require your approval for anything hard to undo, keep a log, and test it on your own examples before go-live. We do not promise it is right every time.",
      },
      {
        q: "What does it cost to run?",
        a: "The AI provider charges by usage, which depends on how much work it does. We estimate this in the quotation, and the agent runs on your own provider account so you see the bill and can set a spending limit.",
      },
      ...COMMON_FAQS,
    ],
  },
  {
    slug: "end-to-end-automation",
    name: "End-to-End Business Automation",
    startingPriceInr: 99999,
    timeline: "8-12 weeks",
    summary: "A planned programme across sales, operations and finance, delivered in stages.",
    problems: [
      "Many small automations that do not talk to each other.",
      "Growth means hiring for data entry.",
      "No single view of the business.",
    ],
    solution:
      "We start with a process audit, rank opportunities by effort and saving, then deliver in stages so each one is useful on its own.",
    flow: ["Process audit", "Prioritised roadmap", "Build in stages", "Monitor and maintain"],
    integrations: ["Everything listed for the other services, scoped to your systems"],
    benefits: ["A roadmap you can budget", "Shared data between functions", "Support after go-live"],
    useCases: ["Order to cash", "Procure to pay", "Hire to onboard"],
    faqs: [
      {
        q: "Do we have to commit to the whole programme?",
        a: "No. Each stage is quoted separately, and you decide whether to continue after it.",
      },
      ...COMMON_FAQS,
    ],
  },
];

export const findService = (slug: string) => SERVICES.find((s) => s.slug === slug);
