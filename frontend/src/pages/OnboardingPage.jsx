import { useNavigate } from "react-router-dom";
import { useState } from "react";
import { createJob, runJobNow, deleteJob, completeOnboarding } from "../api";
import { ROLE_CONTENT } from "./onboardingConfig";
import { useAuth } from "../context/useAuth";
import {
  StepDot,
  StepLine,
  WelcomeStep,
  SampleJobsStep,
  ConfigStep,
  TestStep,
  AccessStep,
  DoneStep,
} from "./onboardingContent";

export default function OnboardingPage() {
  const { user, role, markOnboarded } = useAuth();
  const navigate = useNavigate();
  const content = ROLE_CONTENT[role] || ROLE_CONTENT.user;

  const [step, setStep] = useState(0);
  const [testing, setTesting] = useState(false);
  const [tested, setTested] = useState(false);
  const [testResult, setTestResult] = useState(null);
  const [finishing, setFinishing] = useState(false);

  const next = () => setStep((s) => s + 1);
  const back = () => setStep((s) => s - 1);

  const finish = async () => {
    setFinishing(true);
    try {
      await completeOnboarding();
      markOnboarded();
      navigate("/jobs");
    } catch {
      // Even if API fails, mark locally and proceed
      markOnboarded();
      navigate("/jobs");
    }
  };

  const runTest = async () => {
    setTesting(true);
    let jobId = null;
    try {
      const r = await createJob({
        name: "Onboarding Test",
        command: 'echo "✓ CronManager is working! $(date)"',
        job_type: "shell",
        cron_expr: "* * * * *",
        enabled: 0,
        tags: '["example"]',
        env_vars: "{}",
        retry_count: 0,
        retry_delay: 60,
        timeout_seconds: 10,
        notify_on_fail: 0,
        notify_on_recover: 0,
      });
      jobId = r.data.id;
      const run = await runJobNow(jobId, { wait: 1 });
      setTestResult({
        ok: run.data.exit_code === 0,
        output: run.data.stdout || run.data.stderr || "(no output)",
      });
      setTested(true);
    } catch (e) {
      setTestResult({
        ok: false,
        output: e.response?.data?.error || e.message,
      });
      setTested(true);
    } finally {
      // Always clean up the ephemeral test job so it doesn't litter the jobs list
      if (jobId) {
        try {
          await deleteJob(jobId);
        } catch {
          /* best-effort */
        }
      }
    }
    setTesting(false);
  };

  const STEPS = {
    admin: [
      <WelcomeStep key="welcome" role={role} content={content} user={user} onNext={next} />,
      <SampleJobsStep key="sample" onBack={back} onNext={next} />,
      <ConfigStep key="config" content={content} onBack={back} onNext={next} />,
      <TestStep
        key="test"
        testing={testing}
        tested={tested}
        testResult={testResult}
        onRunTest={runTest}
        onBack={back}
        onNext={next}
      />,
      <DoneStep
        key="done"
        role={role}
        finishing={finishing}
        onFinish={finish}
        onQuickNavigate={async (path) => {
          await finish();
          navigate(path);
        }}
      />,
    ],
    manager: [
      <WelcomeStep key="welcome" role={role} content={content} user={user} onNext={next} />,
      <AccessStep key="access" role={role} content={content} onBack={back} onNext={next} />,
      <DoneStep
        key="done"
        role={role}
        finishing={finishing}
        onFinish={finish}
        onQuickNavigate={async (path) => {
          await finish();
          navigate(path);
        }}
      />,
    ],
    user: [
      <WelcomeStep key="welcome" role={role} content={content} user={user} onNext={next} />,
      <AccessStep key="access" role={role} content={content} onBack={back} onNext={next} />,
      <DoneStep
        key="done"
        role={role}
        finishing={finishing}
        onFinish={finish}
        onQuickNavigate={async (path) => {
          await finish();
          navigate(path);
        }}
      />,
    ],
  };

  const steps = STEPS[role] || STEPS.user;
  const stepNames = content.steps;

  return (
    <div
      className="login-shell"
    >
      <div style={{ width: "100%", maxWidth: 760 }} className="a-pop">
        <div
          style={{
            background: "linear-gradient(180deg, rgba(19,32,51,.94), rgba(16,26,41,.88))",
            borderRadius: 22,
            border: "1px solid rgba(255,255,255,.05)",
            padding: "18px 22px",
            marginBottom: 16,
            boxShadow: "var(--shadow-md)",
          }}
        >
          <div style={{ display: "flex", alignItems: "center" }}>
            {stepNames.map((name, i) => (
              <div
                key={name}
                style={{
                  display: "flex",
                  alignItems: "center",
                  flex: i < stepNames.length - 1 ? 1 : 0,
                }}
              >
                <StepDot
                  n={i + 1}
                  label={name}
                  active={step === i}
                  done={step > i}
                />
                {i < stepNames.length - 1 && <StepLine done={step > i} />}
              </div>
            ))}
          </div>
        </div>

        {/* Card */}
        <div
          style={{
            background: "linear-gradient(180deg, rgba(19,32,51,.96), rgba(11,20,33,.92))",
            border: "1px solid rgba(255,255,255,.06)",
            borderRadius: 26,
            padding: "28px 28px 24px",
            boxShadow: "var(--shadow-lg)",
          }}
        >
          {steps[step]}
        </div>

        {/* Skip link */}
        <div style={{ textAlign: "center", marginTop: 12 }}>
          <button
            onClick={finish}
            style={{
              background: "none",
              border: "none",
              cursor: "pointer",
              fontSize: 12,
              color: "var(--t3)",
              fontFamily: "inherit",
            }}
          >
            Skip setup →
          </button>
        </div>
      </div>
    </div>
  );
}
