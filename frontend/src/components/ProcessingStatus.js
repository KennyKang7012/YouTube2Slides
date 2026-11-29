import React, { useState, useEffect } from 'react';
import './ProcessingStatus.css';
import { getJobStatus } from '../api/api';

function ProcessingStatus({ jobId }) {
  const [status, setStatus] = useState({
    progress: 0,
    message: '等待處理...',
    status: 'pending',
    history: [],
    currentStep: 'queued',
  });
  const [displayProgress, setDisplayProgress] = useState(0);
  const [targetProgress, setTargetProgress] = useState(0);

  // Debug: Log jobId on mount
  useEffect(() => {
    console.log('[ProcessingStatus] Mounted with jobId:', jobId);
  }, [jobId]);

  // Smooth progress animation
  useEffect(() => {
    const animationInterval = setInterval(() => {
      setDisplayProgress((current) => {
        if (current < targetProgress) {
          // Gradually increase progress (faster when far from target, slower when close)
          const diff = targetProgress - current;
          const increment = Math.max(0.5, diff / 10);
          return Math.min(current + increment, targetProgress);
        } else if (current > targetProgress) {
          // Immediately jump down if target decreased
          return targetProgress;
        }
        return current;
      });
    }, 50); // Update animation every 50ms for smooth effect

    return () => clearInterval(animationInterval);
  }, [targetProgress]);

  useEffect(() => {
    if (!jobId) {
      console.log('[ProcessingStatus] No jobId provided, skipping poll');
      return;
    }

    console.log('[ProcessingStatus] Starting poll for jobId:', jobId);
    let isMounted = true;
    const pollStatus = async () => {
      try {
        const jobStatus = await getJobStatus(jobId);
        if (!isMounted) return;

        const newProgress = jobStatus.progress ?? 0;
        const newMessage = jobStatus.message ?? '處理中...';
        const newStatus = jobStatus.status ?? 'processing';

        // Debug: 顯示進度更新
        console.log('[ProcessingStatus] Job Status Update:', {
          jobId: jobId,
          progress: newProgress,
          currentStep: jobStatus.current_step,
          message: newMessage,
          status: newStatus,
          timestamp: new Date().toLocaleTimeString()
        });

        setStatus({
          progress: newProgress,
          message: newMessage,
          status: newStatus,
          history: jobStatus.history ?? [],
          currentStep: jobStatus.current_step ?? null,
        });

        // Update target progress for animation
        setTargetProgress(newProgress);

        if (newStatus === 'completed' || newStatus === 'failed') {
          // When completed, set display progress immediately to 100%
          if (newStatus === 'completed') {
            setDisplayProgress(100);
          }
          console.log('[ProcessingStatus] Job finished, stopping poll');
          return false;
        }
      } catch (err) {
        console.error('[ProcessingStatus] Failed to get job status:', err);
        console.error('[ProcessingStatus] Error details:', {
          message: err.message,
          response: err.response?.data,
          status: err.response?.status
        });
      }
      return true;
    };

    const interval = setInterval(async () => {
      const shouldContinue = await pollStatus();
      if (shouldContinue === false) {
        console.log('[ProcessingStatus] Polling stopped - job completed or failed');
        clearInterval(interval);
      }
    }, 500);

    // Fetch immediately instead of waiting for the first interval tick
    pollStatus();

    return () => {
      console.log('[ProcessingStatus] Cleanup: stopping poll for jobId:', jobId);
      isMounted = false;
      clearInterval(interval);
    };
  }, [jobId]);

  const isComplete = status.status === 'completed';
  const isFailed = status.status === 'failed';

  return (
    <div className="processing-status">
      <h2>處理進度</h2>

      {!isComplete && !isFailed && <div className="spinner" aria-hidden="true"></div>}
      {isComplete && <div className="status-badge status-badge--success">已完成</div>}
      {isFailed && <div className="status-badge status-badge--error">處理失敗</div>}

      {/* 進度條 */}
      <div className="progress-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow={Math.round(displayProgress)}>
        <div
          className="progress-fill"
          style={{
            width: `${displayProgress}%`,
            transition: 'width 0.3s ease-out'
          }}
        ></div>
      </div>
      <p className="progress-text">{Math.round(displayProgress)}%</p>
      <p className="status-message">{status.message}</p>
    </div>
  );
}

export default ProcessingStatus;
