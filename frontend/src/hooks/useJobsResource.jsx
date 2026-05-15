import { useCallback, useEffect, useState } from "react";

import {
  getJobs,
  getAllTags,
  deleteJob,
  toggleJob,
  runJobNow,
  generateWebhook,
  revokeWebhook,
  bulkAction,
} from "../api";

export default function useJobsResource(activeTag) {
  const [jobs, setJobs] = useState([]);
  const [tags, setTags] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [jobsRes, tagsRes] = await Promise.all([getJobs(activeTag), getAllTags()]);
      setJobs(jobsRes.data);
      setTags(tagsRes.data);
    } catch (err) {
      setError(`Failed to load jobs: ${err.response?.data?.error || err.message}`);
    } finally {
      setLoading(false);
    }
  }, [activeTag]);

  useEffect(() => {
    Promise.resolve().then(load);
  }, [load]);

  const deleteEntry = useCallback(
    async (id) => {
      await deleteJob(id);
      await load();
    },
    [load],
  );

  const toggleEntry = useCallback(
    async (id) => {
      await toggleJob(id);
      await load();
    },
    [load],
  );

  const runEntry = useCallback(async (jobId) => runJobNow(jobId), []);

  const generateHook = useCallback(async (jobId) => {
    const res = await generateWebhook(jobId);
    return res.data.webhook_secret;
  }, []);

  const revokeHook = useCallback(async (jobId) => revokeWebhook(jobId), []);

  const bulk = useCallback(
    async (action, ids) => {
      await bulkAction(action, ids);
      await load();
    },
    [load],
  );

  return {
    jobs,
    tags,
    loading,
    error,
    load,
    deleteEntry,
    toggleEntry,
    runEntry,
    generateHook,
    revokeHook,
    bulk,
  };
}
