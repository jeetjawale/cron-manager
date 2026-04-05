export const ROLE_CONTENT = {
  admin: {
    title: "Welcome, Admin!",
    subtitle: "You have full access to CronManager. Let's get you set up.",
    color: "var(--accent)",
    steps: ["Welcome", "Sample Jobs", "Configuration", "Test", "Done"],
    features: [
      {
        icon: "🌱",
        title: "1 starter job loaded",
        desc: "A safe Hello World example is waiting in your jobs list",
      },
      {
        icon: "👥",
        title: "Full user management",
        desc: "Invite team members, set roles from the Users page",
      },
      {
        icon: "🔐",
        title: "Invite-based access",
        desc: "Create expiring invite tokens for admins, managers, or users",
      },
      {
        icon: "🔒",
        title: "Security active",
        desc: "Rate limiting, command sanitization, JWT auth enabled",
      },
      {
        icon: "📊",
        title: "Analytics dashboard",
        desc: "Track job success rates, run history and failures",
      },
      {
        icon: "🔗",
        title: "Pipelines & webhooks",
        desc: "Chain jobs together or trigger from external services",
      },
    ],
    config: [
      {
        key: "JWT_SECRET_KEY",
        required: true,
        desc: "Min 32 chars — change from default",
      },
      {
        key: "ANTHROPIC_API_KEY",
        required: false,
        desc: "For AI cron expression generator",
      },
      {
        key: "TELEGRAM_BOT_TOKEN",
        required: false,
        desc: "Telegram notifications on job failure",
      },
      { key: "SMTP_HOST", required: false, desc: "Email notifications" },
    ],
  },
  manager: {
    title: "Welcome, Manager!",
    subtitle: "You can view and manage all jobs across the team.",
    color: "var(--amber)",
    steps: ["Welcome", "Your Access", "Done"],
    features: [
      {
        icon: "👁",
        title: "See all jobs",
        desc: "You can view, edit and run every job in the system",
      },
      {
        icon: "➕",
        title: "Create jobs",
        desc: "Create shell, HTTP, SSH, and port monitor jobs",
      },
      {
        icon: "🔗",
        title: "Pipelines",
        desc: "Chain jobs together and run them in sequence",
      },
      {
        icon: "🔔",
        title: "Webhooks",
        desc: "Generate webhook URLs to trigger jobs externally",
      },
      {
        icon: "📊",
        title: "Analytics",
        desc: "View dashboard stats and job success rates",
      },
      {
        icon: "❌",
        title: "No user management",
        desc: "Contact an admin to invite or manage team members",
      },
    ],
  },
  user: {
    title: "Welcome!",
    subtitle: "You're all set to start scheduling jobs.",
    color: "var(--green)",
    steps: ["Welcome", "Your Access", "Done"],
    features: [
      {
        icon: "➕",
        title: "Create your own jobs",
        desc: "Shell commands, HTTP requests, SSH, Port monitoring",
      },
      {
        icon: "⏱",
        title: "Flexible scheduling",
        desc: "Use cron expressions or the AI generator to set schedules",
      },
      {
        icon: "🔔",
        title: "Notifications",
        desc: "Get Telegram or email alerts when your jobs fail",
      },
      {
        icon: "🔗",
        title: "Pipelines",
        desc: "Chain your jobs together to run in sequence",
      },
      {
        icon: "🔒",
        title: "Your jobs only",
        desc: "You can only see and manage jobs you create",
      },
      {
        icon: "👤",
        title: "Need more access?",
        desc: "Ask an admin to promote you to Manager role",
      },
    ],
  },
};
